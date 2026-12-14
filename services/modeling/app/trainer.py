from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import zipfile
from typing import Any

import lightgbm as lgb
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold

from app.schemas import PredictionResponse, TargetPrediction, TrainingConfig, TrainingRequest


class ModelingError(ValueError):
    pass


def train_bundle(request: TrainingRequest) -> bytes:
    records = request.records
    features = _unique_names(request.features, "feature")
    targets = _unique_names(request.targets, "target")
    if len(records) < request.config.minimum_records:
        raise ModelingError(
            f"At least {request.config.minimum_records} records are required; "
            f"received {len(records)}"
        )
    encoded_features, encodings = _encode_features(records, features)
    target_values = _target_matrix(records, targets)

    random_seed = request.config.random_seed
    metrics: dict[str, Any] = {}
    importance: dict[str, dict[str, float]] = {}
    model_members: dict[str, dict[str, str]] = {}
    fold_rows: list[dict[str, Any]] = []
    model_files: dict[str, str] = {}
    warnings: list[str] = []

    if len(records) < 30:
        warnings.append(
            "Fewer than 30 records: use the uncertainty interval for screening, "
            "not release decisions."
        )

    for target_index, target in enumerate(targets):
        target_vector = target_values[:, target_index]
        target_mask = np.isfinite(target_vector)
        target_record_count = int(target_mask.sum())
        if target_record_count < request.config.minimum_records:
            raise ModelingError(
                f"Target '{target}' has {target_record_count} finite records; "
                f"at least {request.config.minimum_records} are required"
            )
        target_features = encoded_features[target_mask]
        target_vector = target_vector[target_mask]
        cv = _cross_validate(target_features, target_vector, request.config, random_seed)
        metrics[target] = cv["metrics"]
        metrics[target]["record_count"] = target_record_count
        fold_rows.extend({"target": target, **row} for row in cv["fold_rows"])
        point_model = _fit_model(target_features, target_vector, request.config, random_seed)
        lower_model = _fit_model(
            target_features,
            target_vector,
            request.config,
            random_seed + 1,
            objective="quantile",
            alpha=0.1,
        )
        upper_model = _fit_model(
            target_features,
            target_vector,
            request.config,
            random_seed + 2,
            objective="quantile",
            alpha=0.9,
        )
        slug = _slug(target)
        members = {
            "mean": f"models/{slug}.mean.txt",
            "p10": f"models/{slug}.p10.txt",
            "p90": f"models/{slug}.p90.txt",
        }
        model_files[members["mean"]] = point_model.booster_.model_to_string()
        model_files[members["p10"]] = lower_model.booster_.model_to_string()
        model_files[members["p90"]] = upper_model.booster_.model_to_string()
        model_members[target] = members
        importance[target] = _normalized_importance(point_model, features)

    aggregate_importance = {
        feature: round(float(np.mean([importance[t][feature] for t in targets])), 8)
        for feature in features
    }
    aggregate_r2 = _finite_mean(
        [
            metrics[target]["mean"]["r2"]
            for target in targets
            if metrics[target]["mean"]["r2"] is not None
        ]
    )
    metadata = {
        "schema_version": "polymer-scope.lightgbm.bundle/v1",
        "algorithm": "LightGBM multi-target regression with quantile uncertainty",
        "features": features,
        "targets": targets,
        "encodings": encodings,
        "models": model_members,
        "metrics": metrics,
        "aggregate": {
            "mean_r2": aggregate_r2,
            "record_count": len(records),
            "feature_count": len(features),
            "target_count": len(targets),
        },
        "feature_importance": aggregate_importance,
        "target_feature_importance": importance,
        "warnings": warnings,
        "config": request.config.model_dump(),
        "lightgbm_version": lgb.__version__,
    }
    provenance = {
        "inputs": {
            "record_count": len(records),
            "features": features,
            "targets": targets,
            "sha256": _records_sha256(records),
        },
        "algorithm": metadata["algorithm"],
        "random_seed": random_seed,
        "versions": {
            "lightgbm": lgb.__version__,
            "numpy": np.__version__,
        },
    }

    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        _writestr(bundle, "metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
        _writestr(bundle, "provenance.json", json.dumps(provenance, ensure_ascii=False, indent=2))
        _writestr(bundle, "cv-predictions.csv", _fold_csv(fold_rows))
        for path, content in model_files.items():
            _writestr(bundle, path, content)
    return output.getvalue()


def predict_bundle(bundle_bytes: bytes, features: dict[str, Any]) -> PredictionResponse:
    metadata, models = _read_bundle(bundle_bytes)
    feature_names = [str(value) for value in metadata["features"]]
    encodings = metadata.get("encodings", {})
    vector = np.asarray(
        [_encode_value(features.get(name), encodings.get(name)) for name in feature_names],
        dtype=np.float32,
    ).reshape(1, -1)
    predictions: dict[str, TargetPrediction] = {}
    warnings = list(metadata.get("warnings", []))

    for target in metadata["targets"]:
        members = metadata["models"][target]
        member_text = {kind: models[path] for kind, path in members.items()}
        mean = float(lgb.Booster(model_str=member_text["mean"]).predict(vector)[0])
        p10 = float(lgb.Booster(model_str=member_text["p10"]).predict(vector)[0])
        p90 = float(lgb.Booster(model_str=member_text["p90"]).predict(vector)[0])
        p10, p90 = sorted((p10, p90))
        residual_q90 = float(metadata["metrics"][target]["mean"].get("residual_q90") or 0.0)
        predictions[target] = TargetPrediction(
            mean=round(mean, 6),
            p10=round(p10, 6),
            p90=round(p90, 6),
            conformal_low=round(mean - residual_q90, 6),
            conformal_high=round(mean + residual_q90, 6),
            uncertainty=round(residual_q90, 6),
        )
    return PredictionResponse(
        schema_version=str(metadata["schema_version"]),
        predictions=predictions,
        warnings=warnings,
    )


def _cross_validate(
    features: np.ndarray,
    target: np.ndarray,
    config: TrainingConfig,
    random_seed: int,
) -> dict[str, Any]:
    n_splits = min(config.n_splits, len(target))
    repeat_rows: list[dict[str, Any]] = []
    residual_pool: list[np.ndarray] = []
    for repeat in range(config.repeats):
        splitter = KFold(
            n_splits=n_splits,
            shuffle=True,
            random_state=random_seed + repeat,
        )
        predictions = np.full(len(target), np.nan, dtype=float)
        for fold, (train_index, test_index) in enumerate(splitter.split(features)):
            model = _fit_model(
                features[train_index],
                target[train_index],
                config,
                random_seed + repeat * 100 + fold,
            )
            predictions[test_index] = model.predict(features[test_index])
        errors = predictions - target
        residual_pool.append(np.abs(errors))
        repeat_rows.append(
            {
                "repeat": repeat + 1,
                "rmse": _safe_metric(np.sqrt(mean_squared_error(target, predictions))),
                "mae": _safe_metric(mean_absolute_error(target, predictions)),
                "r2": _safe_metric(r2_score(target, predictions)),
            }
        )
    residuals = np.concatenate(residual_pool)
    return {
        "metrics": {
            "mean": {
                "rmse": _finite_mean([row["rmse"] for row in repeat_rows]),
                "mae": _finite_mean([row["mae"] for row in repeat_rows]),
                "r2": _finite_mean([row["r2"] for row in repeat_rows]),
                "residual_q90": round(float(np.quantile(residuals, 0.9)), 8),
            },
            "repeats": repeat_rows,
            "n_splits": n_splits,
            "n_repeats": config.repeats,
        },
        "fold_rows": repeat_rows,
    }


def _fit_model(
    features: np.ndarray,
    target: np.ndarray,
    config: TrainingConfig,
    random_seed: int,
    *,
    objective: str = "regression",
    alpha: float | None = None,
) -> lgb.LGBMRegressor:
    model = lgb.LGBMRegressor(
        objective=objective,
        alpha=alpha,
        n_estimators=config.n_estimators,
        learning_rate=config.learning_rate,
        num_leaves=min(config.num_leaves, max(3, len(target) // 2)),
        min_child_samples=min(3, max(1, len(target) // 8)),
        subsample=0.9,
        colsample_bytree=0.9,
        reg_lambda=0.25,
        random_state=random_seed,
        n_jobs=1,
        verbosity=-1,
    )
    model.fit(features, target)
    return model


def _encode_features(
    records: list[dict[str, Any]],
    features: list[str],
) -> tuple[np.ndarray, dict[str, Any]]:
    matrix = np.zeros((len(records), len(features)), dtype=np.float32)
    encodings: dict[str, Any] = {}
    for column, name in enumerate(features):
        values = [record.get(name) for record in records]
        numeric_values = _numeric_values(values)
        if numeric_values is not None:
            matrix[:, column] = numeric_values
            encodings[name] = {"kind": "numeric"}
            continue
        categories = sorted(
            {str(value) if value is not None else "__missing__" for value in values}
        )
        mapping = {value: index for index, value in enumerate(categories)}
        matrix[:, column] = [
            float(mapping[str(value) if value is not None else "__missing__"]) for value in values
        ]
        encodings[name] = {"kind": "categorical", "mapping": mapping}
    return matrix, encodings


def _target_matrix(records: list[dict[str, Any]], targets: list[str]) -> np.ndarray:
    matrix = np.full((len(records), len(targets)), np.nan, dtype=float)
    for row, record in enumerate(records):
        for column, target in enumerate(targets):
            value = record.get(target)
            try:
                numeric = float(value)
            except (TypeError, ValueError):
                continue
            if math.isfinite(numeric):
                matrix[row, column] = numeric
    return matrix


def _numeric_values(values: list[Any]) -> np.ndarray | None:
    result = np.zeros(len(values), dtype=np.float32)
    for index, value in enumerate(values):
        if value is None or value == "":
            result[index] = np.nan
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(numeric):
            return None
        result[index] = numeric
    return result


def _encode_value(value: Any, encoding: dict[str, Any] | None) -> float:
    if not encoding:
        return float("nan")
    if encoding.get("kind") == "numeric":
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return float("nan")
        return numeric if math.isfinite(numeric) else float("nan")
    mapping = encoding.get("mapping", {})
    return float(mapping.get(str(value) if value is not None else "__missing__", -1))


def _normalized_importance(model: lgb.LGBMRegressor, features: list[str]) -> dict[str, float]:
    raw = np.asarray(model.booster_.feature_importance(importance_type="gain"), dtype=float)
    total = float(raw.sum())
    if total <= 0:
        return {feature: 0.0 for feature in features}
    return {feature: round(float(raw[index] / total), 8) for index, feature in enumerate(features)}


def _read_bundle(bundle_bytes: bytes) -> tuple[dict[str, Any], dict[str, str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(bundle_bytes)) as bundle:
            names = set(bundle.namelist())
            required = {"metadata.json", "provenance.json"}
            if not required <= names:
                raise ModelingError("Model bundle is missing required metadata")
            metadata = json.loads(bundle.read("metadata.json"))
            model_paths = {
                path for members in metadata.get("models", {}).values() for path in members.values()
            }
            if not model_paths <= names:
                raise ModelingError("Model bundle is missing one or more LightGBM model files")
            models = {path: bundle.read(path).decode("utf-8") for path in model_paths}
            return metadata, models
    except (zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ModelingError("Model bundle is invalid") from exc


def _unique_names(values: list[str], label: str) -> list[str]:
    cleaned = [value.strip() for value in values if value.strip()]
    if len(cleaned) != len(values):
        raise ModelingError(f"{label} names cannot be empty")
    if len(set(cleaned)) != len(cleaned):
        raise ModelingError(f"{label} names must be unique")
    return cleaned


def _safe_metric(value: float) -> float | None:
    numeric = float(value)
    return round(numeric, 8) if math.isfinite(numeric) else None


def _finite_mean(values: list[float | None]) -> float | None:
    finite = [float(value) for value in values if value is not None and math.isfinite(float(value))]
    return round(float(np.mean(finite)), 8) if finite else None


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_.-]+", "-", value).strip("-").lower()
    return slug or hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def _records_sha256(records: list[dict[str, Any]]) -> str:
    payload = json.dumps(records, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _fold_csv(rows: list[dict[str, Any]]) -> str:
    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["target", "repeat", "rmse", "mae", "r2"],
    )
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def _writestr(bundle: zipfile.ZipFile, path: str, content: str) -> None:
    info = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    bundle.writestr(info, content)

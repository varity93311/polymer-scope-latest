# PolymerScope modeling worker

Small-data tabular modeling for the process-structure-property loop. The service uses LightGBM for multi-target regression and quantile models for uncertainty.

LightGBM 4.7.0 is pinned in `services/modeling/uv.lock`; the matching upstream source is available as the `third_party/lightgbm` submodule.

```powershell
cd services/modeling
uv sync
uv run uvicorn app.main:app --reload --port 8101
```

## Endpoints

- `GET /health`
- `GET /capabilities`
- `POST /v1/train`
- `POST /v1/predict`

Training accepts numeric and categorical features. Each target is trained independently with repeated K-fold cross-validation, a point model, P10/P90 quantile models, and a conformal residual interval. The response is a ZIP containing native LightGBM text models, metadata, feature importance, cross-validation metrics, and provenance.

Prediction accepts the model ZIP and a JSON feature object. A production deployment should use the optional `POLYMER_SCOPE_WORKER_TOKEN`, place the worker behind TLS, and persist the returned bundle in object storage.

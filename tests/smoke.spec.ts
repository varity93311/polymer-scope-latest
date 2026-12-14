import { expect, test, type Page, type TestInfo } from "@playwright/test";

const POROUS_PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAKAAAACACAAAAACpCD3HAAABi0lEQVR4nO3ZXW6DQAwE4GHUk/ngPkkOE1VVpZRsYImVeGjme0hY82INLMvPcoE2QhwhjhBHiCPEEeIIcYQ4QhwhjhBHiCPEEeIIcYQ4QhwhjhBHiCPEEeK+Hu+K759Es+Wy1Z5Ai8tlu732Frnf32r0ZoQ4jorryDojJMRxULsPrDFCQhwhjhBHnLDBnKi8DSGOo+I6sM7FmBDHYfVvZK13M8tJ7wdPcEetghBHnPep7inx85ea52DcDlLvEMfGSKHB2Bl3NxgTlc4GY7LW1WAcqHY0GAfr/+hCTXxEg/HEnkkfkuALucEqJ6iRYD6xZ5IPsUiCebD+/kOcB6o952BO1vomSU5Uemdx7oz7LzO5MZJ5eRTSbxZewStJlROscoJVTrDKCaq95Z80/xWrZS2O343UPAdjsKXUYDzYHvMsrn7ucYJVTvB8CebGaMCH+N5taPtrXUeCOdhSe3AP7buZIzxJqpxglROscoJVTrDKCVY5wSonWOUEq5xglROscoJVTrDKCVbJJ3gFsCswSxO6+bsAAAAASUVORK5CYII=",
  "base64",
);

async function navigate(page: Page, label: string, testInfo: TestInfo) {
  if (testInfo.project.name.startsWith("mobile")) {
    await page.getByRole("button", { name: "打开导航" }).click();
  }
  await page
    .getByRole("navigation", { name: "工作区导航" })
    .getByRole("button", { name: label })
    .click();
}

test("dashboard renders real canvas pixels and completes the research loop", async ({
  page,
}, testInfo) => {
  test.setTimeout(60_000);
  test.skip(testInfo.project.name.startsWith("mobile"), "full workflow is covered on desktop");
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "微观结构观测台" })).toBeVisible();
  await expect(page.getByText("POLYMER", { exact: true })).toBeVisible();
  await expect(page.getByText("材料研发工作区").first()).toBeVisible();

  const canvas = page.locator("canvas").first();
  await expect(canvas).toBeVisible();

  const readCanvasStats = () => canvas.evaluate((element) => {
    const target = element as HTMLCanvasElement;
    const context = target.getContext("2d");
    if (!context || !target.width || !target.height) {
      return { width: target.width, height: target.height, ratio: 0, colors: 0 };
    }

    const pixels = context.getImageData(0, 0, target.width, target.height).data;
    let opaque = 0;
    const colors = new Set<string>();
    const stride = Math.max(4, Math.floor(pixels.length / 20_000 / 4) * 4);

    for (let index = 0; index < pixels.length; index += stride) {
      if (pixels[index + 3] > 0) opaque += 1;
      if (colors.size < 128) {
        colors.add(`${pixels[index]}-${pixels[index + 1]}-${pixels[index + 2]}`);
      }
    }

    return {
      width: target.width,
      height: target.height,
      ratio: opaque / Math.ceil(pixels.length / stride),
      colors: colors.size,
    };
  });

  await expect
    .poll(async () => (await readCanvasStats()).ratio, { timeout: 10_000 })
    .toBeGreaterThan(0.95);
  const canvasStats = await readCanvasStats();
  expect(canvasStats.width).toBeGreaterThan(100);
  expect(canvasStats.height).toBeGreaterThan(100);
  expect(canvasStats.colors).toBeGreaterThan(20);

  await page.getByRole("button", { name: "导入数据", exact: true }).first().click();
  await expect(page.getByRole("dialog", { name: "导入原始数据" })).toBeVisible();
  await page.locator('input[type="file"]').setInputFiles({
    name: "micrograph.png",
    mimeType: "image/png",
    buffer: POROUS_PNG,
  });
  await page.getByRole("button", { name: "创建导入任务" }).click();
  await expect(page.getByText(/已导入 1 个文件/)).toBeVisible({ timeout: 20_000 });

  await navigate(page, "数据集", testInfo);
  await page.getByRole("button", { name: "创建标注任务", exact: true }).first().click();
  const annotationDialog = page.getByRole("dialog", { name: "创建标注任务" });
  await expect(annotationDialog).toBeVisible();
  await annotationDialog.getByRole("button", { name: "创建标注任务", exact: true }).click();
  await expect(page.getByText(/标注任务已创建/)).toBeVisible();
  const annotationRow = page
    .getByText("孔隙边界复核", { exact: true })
    .first()
    .locator("xpath=ancestor::div[.//button[normalize-space()='推进']][1]");
  await annotationRow.getByRole("button", { name: "推进" }).first().click();
  await expect(page.getByText(/已推进到 in_progress/)).toBeVisible();

  await navigate(page, "实验与运行", testInfo);
  await page.getByRole("button", { name: "新建运行", exact: true }).click();
  const runDialog = page.getByRole("dialog", { name: "新建分析运行" });
  await expect(runDialog).toBeVisible();
  await expect(runDialog.getByLabel("分析流水线")).toHaveValue("PIPE-CLASSICAL-PORE");
  await runDialog.getByRole("button", { name: "启动运行" }).click();
  await expect(page.getByText(/已启动/)).toBeVisible();

  let runId = "";
  await expect
    .poll(
      async () => {
        const response = await page.request.get("/backend/api/v1/runs");
        expect(response.ok()).toBeTruthy();
        const runs = (await response.json()) as Array<{
          id: string;
          name: string;
          dataset: string;
          status: string;
          config: Record<string, unknown>;
        }>;
        const latest = runs.find(
          (run) => run.name === "Classical Pore Morphology" && run.config.analysis_mode === "time_series",
        );
        runId = latest?.id ?? "";
        return latest?.status;
      },
      { timeout: 30_000 },
    )
    .toBe("completed");

  const detailResponse = await page.request.get(`/backend/api/v1/runs/${runId}`);
  expect(detailResponse.ok()).toBeTruthy();
  const detail = (await detailResponse.json()) as {
    artifacts: Array<{
      id: string;
      type: string;
      checksum: string | null;
      content: Record<string, unknown> | null;
    }>;
  };
  const artifactTypes = new Set(detail.artifacts.map((artifact) => artifact.type));
  expect([...artifactTypes]).toEqual(
    expect.arrayContaining([
      "mask",
      "metrics",
      "summary",
      "tracks",
      "events",
      "timeline",
      "provenance",
    ]),
  );
  expect(detail.artifacts.every((artifact) => artifact.checksum)).toBeTruthy();
  const metrics = detail.artifacts.find((artifact) => artifact.type === "metrics");
  expect(Number(metrics?.content?.object_count)).toBeGreaterThanOrEqual(3);

  await navigate(page, "实验与运行", testInfo);
  const runRow = page.getByRole("row").filter({ hasText: runId });
  await runRow.click();
  await expect(page.getByRole("link", { name: "metrics", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "mask", exact: true })).toBeVisible();

  const decisionsResponse = await page.request.get("/backend/api/v1/decisions");
  const decisions = (await decisionsResponse.json()) as Array<{
    id: string;
    title: string;
    status: string;
    source_run_ids: string[];
  }>;
  const generated = decisions.find((decision) => decision.source_run_ids.includes(runId));
  expect(generated).toBeTruthy();

  await navigate(page, "决策中心", testInfo);
  await expect(page.getByText(generated!.title, { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "接受并生成实验" }).click();
  await expect(page.getByText(/建议已接受/)).toBeVisible();

  await expect
    .poll(async () => {
      const response = await page.request.get("/backend/api/v1/decisions");
      const latest = (await response.json()) as Array<{ id: string; status: string }>;
      return latest.find((decision) => decision.id === generated!.id)?.status;
    })
    .toBe("accepted");

  const auditResponse = await page.request.get("/backend/api/v1/audit-events?limit=100");
  const audit = (await auditResponse.json()) as Array<{ action: string }>;
  const actions = new Set(audit.map((event) => event.action));
  expect([...actions]).toEqual(
    expect.arrayContaining([
      "dataset.imported",
      "run.completed",
      "decision.accepted",
      "annotation.updated",
    ]),
  );

  await navigate(page, "图像工作台", testInfo);
  await expect(page.getByRole("heading", { name: "图像工作台" })).toBeVisible();

  await page.screenshot({
    path: testInfo.outputPath("desktop-dashboard.png"),
    fullPage: true,
  });
});

test("z-stack run renders a non-empty 3D pore network", async ({ page }, testInfo) => {
  test.setTimeout(60_000);
  test.skip(testInfo.project.name.startsWith("mobile"), "3D workflow is covered on desktop");
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "微观结构观测台" })).toBeVisible();

  await page.getByRole("button", { name: "导入数据", exact: true }).first().click();
  await expect(page.getByRole("dialog", { name: "导入原始数据" })).toBeVisible();
  await page.locator('input[type="file"]').setInputFiles(
    Array.from({ length: 7 }, (_, index) => ({
      name: `zstack-${String(index).padStart(3, "0")}.png`,
      mimeType: "image/png",
      buffer: POROUS_PNG,
    })),
  );
  await page.getByRole("button", { name: "创建导入任务" }).click();
  await expect(page.getByText(/已导入 7 个文件/)).toBeVisible({ timeout: 20_000 });

  await navigate(page, "实验与运行", testInfo);
  await page.getByRole("button", { name: "新建运行", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "新建分析运行" });
  await expect(dialog).toBeVisible();
  await dialog.getByLabel("分析模式").selectOption("z_stack");
  await expect(dialog.getByLabel("分析流水线")).toHaveValue("PIPE-CLASSICAL-ZSTACK");
  await dialog.getByRole("button", { name: "启动运行" }).click();
  await expect(page.getByText(/已启动/)).toBeVisible();

  let runId = "";
  await expect
    .poll(
      async () => {
        const response = await page.request.get("/backend/api/v1/runs");
        expect(response.ok()).toBeTruthy();
        const runs = (await response.json()) as Array<{
          id: string;
          name: string;
          status: string;
          config: Record<string, unknown>;
        }>;
        const latest = runs.find(
          (run) => run.name === "Classical Z-stack Pore Network" && run.config.analysis_mode === "z_stack",
        );
        runId = latest?.id ?? "";
        return latest?.status;
      },
      { timeout: 30_000 },
    )
    .toBe("completed");

  const detail = (await (await page.request.get(`/backend/api/v1/runs/${runId}`)).json()) as {
    artifacts: Array<{
      type: string;
      content: Record<string, unknown> | null;
    }>;
  };
  const artifacts = new Map(detail.artifacts.map((artifact) => [artifact.type, artifact]));
  expect([...artifacts.keys()]).toEqual(
    expect.arrayContaining(["volume", "network", "pore_objects", "metrics"]),
  );
  const network = artifacts.get("network")?.content as {
    nodes: Array<Record<string, unknown>>;
  };
  expect(network.nodes.length).toBeGreaterThan(0);
  expect(network.nodes[0]).toHaveProperty("centroid_z_um");

  const runRow = page.getByRole("row").filter({ hasText: runId });
  await runRow.click();
  await expect(page.getByRole("link", { name: "volume", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "network", exact: true })).toBeVisible();
  const viewer = page.getByRole("img", { name: /3D 孔隙网络/ });
  await expect(viewer).toBeVisible();
  const canvas = viewer.locator("canvas");
  await expect(canvas).toBeVisible();
  const readNetworkCanvasStats = () => canvas.evaluate((element) => {
    const source = element as HTMLCanvasElement;
    const copy = document.createElement("canvas");
    copy.width = source.width;
    copy.height = source.height;
    const context = copy.getContext("2d");
    if (!context || !source.width || !source.height) {
      return { width: source.width, height: source.height, nonBackground: 0, colors: 0 };
    }
    context.drawImage(source, 0, 0);
    const pixels = context.getImageData(0, 0, copy.width, copy.height).data;
    const stride = Math.max(4, Math.floor(pixels.length / 40_000 / 4) * 4);
    const colors = new Set<string>();
    let nonBackground = 0;
    for (let index = 0; index < pixels.length; index += stride) {
      const red = pixels[index];
      const green = pixels[index + 1];
      const blue = pixels[index + 2];
      if (Math.abs(red - 247) + Math.abs(green - 248) + Math.abs(blue - 244) > 18) {
        nonBackground += 1;
      }
      if (colors.size < 256) colors.add(`${red}-${green}-${blue}`);
    }
    return { width: source.width, height: source.height, nonBackground, colors: colors.size };
  });
  await expect.poll(async () => (await readNetworkCanvasStats()).nonBackground).toBeGreaterThan(100);
  const networkCanvasStats = await readNetworkCanvasStats();
  expect(networkCanvasStats.width).toBeGreaterThan(100);
  expect(networkCanvasStats.height).toBeGreaterThan(100);
  expect(networkCanvasStats.colors).toBeGreaterThan(8);

  await page.screenshot({
    path: testInfo.outputPath("desktop-zstack.png"),
    fullPage: true,
  });
});

test("LightGBM training registers and promotes a production model", async ({ page }, testInfo) => {
  test.setTimeout(150_000);
  test.skip(testInfo.project.name.startsWith("mobile"), "training workflow is covered on desktop");
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "微观结构观测台" })).toBeVisible();

  await navigate(page, "模型注册", testInfo);
  await expect(page.getByRole("heading", { name: "模型注册与集成" })).toBeVisible();
  await page.getByRole("button", { name: "训练模型" }).click();

  const dialog = page.getByRole("dialog", { name: "训练结构-性能模型" });
  await expect(dialog).toBeVisible();
  const trainingName = `E2E LightGBM ${Date.now()}`;
  await dialog.getByLabel("任务名称").fill(trainingName);
  await dialog.getByRole("button", { name: "开始训练" }).click();
  await expect(page.getByText(/训练任务已启动/)).toBeVisible({ timeout: 30_000 });

  let trainingJob:
    | {
        id: string;
        status: string;
        model_id: string | null;
        bundle_sha256: string | null;
        metrics: Record<string, { mean?: { r2?: number | null } }>;
      }
    | undefined;
  await expect
    .poll(
      async () => {
        const response = await page.request.get("/backend/api/v1/training-jobs");
        expect(response.ok()).toBeTruthy();
        const jobs = (await response.json()) as Array<{
          id: string;
          name: string;
          status: string;
          model_id: string | null;
          bundle_sha256: string | null;
          metrics: Record<string, { mean?: { r2?: number | null } }>;
        }>;
        trainingJob = jobs.find((job) => job.name === trainingName);
        return trainingJob?.status;
      },
      { timeout: 120_000 },
    )
    .toBe("completed");

  expect(trainingJob?.model_id).toBeTruthy();
  expect(trainingJob?.bundle_sha256).toHaveLength(64);
  const r2Values = Object.values(trainingJob?.metrics ?? {})
    .map((target) => target.mean?.r2)
    .filter((value): value is number => typeof value === "number");
  expect(r2Values.length).toBeGreaterThan(0);

  const modelResponse = await page.request.get(`/backend/api/v1/models/${trainingJob!.model_id}`);
  expect(modelResponse.ok()).toBeTruthy();
  const model = (await modelResponse.json()) as { id: string; name: string; status: string };
  expect(model.status).toBe("candidate");
  const promote = page.getByRole("button", { name: `将 ${model.name} 设为生产` });
  await expect(promote).toBeVisible({ timeout: 30_000 });
  await promote.click();
  await expect(page.getByText(/模型已更新/)).toBeVisible();
  await expect
    .poll(async () => {
      const response = await page.request.get(`/backend/api/v1/models/${model.id}`);
      return ((await response.json()) as { status: string }).status;
    })
    .toBe("production");

  const audit = (await (await page.request.get("/backend/api/v1/audit-events?limit=100")).json()) as Array<{
    action: string;
  }>;
  expect(audit.map((event) => event.action)).toEqual(
    expect.arrayContaining(["training.completed", "model.candidate_registered", "model.production"]),
  );

  await page.screenshot({
    path: testInfo.outputPath("desktop-modeling.png"),
    fullPage: true,
  });
});

test("mobile layout has no page-level horizontal overflow", async ({ page }, testInfo) => {
  test.setTimeout(60_000);
  await page.goto("/");
  test.skip(!testInfo.project.name.startsWith("mobile"), "mobile project only");
  await expect(page.getByRole("heading", { name: "微观结构观测台" })).toBeVisible();

  const dimensions = await page.evaluate(() => ({
    viewport: window.innerWidth,
    page: document.documentElement.scrollWidth,
  }));
  expect(dimensions.page).toBeLessThanOrEqual(dimensions.viewport + 1);

  await navigate(page, "图像工作台", testInfo);
  await expect(page.getByRole("heading", { name: "图像工作台" })).toBeVisible();

  await page.screenshot({
    path: testInfo.outputPath("mobile-dashboard.png"),
    fullPage: true,
  });
});

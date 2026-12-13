import { expect, test } from "@playwright/test";

test("dashboard renders real canvas pixels and supports core workflows", async ({ page }, testInfo) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { name: "微观结构观测台" })).toBeVisible();
  if (testInfo.project.name.startsWith("desktop")) {
    await expect(page.getByText("POLYMER", { exact: true })).toBeVisible();
  }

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
    name: "micrograph.tif",
    mimeType: "image/tiff",
    buffer: Buffer.from("II*\u0000demo"),
  });
  await page.getByRole("button", { name: "创建导入任务" }).click();
  await expect(page.getByText(/已导入 1 个文件/)).toBeVisible();

  await page.getByRole("button", { name: "新建分析", exact: true }).first().click();
  await expect(page.getByRole("dialog", { name: "新建分析运行" })).toBeVisible();
  await page.getByRole("button", { name: "启动运行" }).click();
  await expect(page.getByText(/已写入运行队列/)).toBeVisible();

  if (testInfo.project.name.startsWith("mobile")) {
    await page.getByRole("button", { name: "打开导航" }).click();
  }
  await page.getByRole("button", { name: "图像工作台", exact: true }).click();
  await expect(page.getByRole("heading", { name: "图像工作台" })).toBeVisible();

  await page.screenshot({
    path: testInfo.outputPath("desktop-dashboard.png"),
    fullPage: true,
  });
});

test("mobile layout has no page-level horizontal overflow", async ({ page }, testInfo) => {
  await page.goto("/");
  test.skip(!testInfo.project.name.startsWith("mobile"), "mobile project only");
  await expect(page.getByRole("heading", { name: "微观结构观测台" })).toBeVisible();

  const dimensions = await page.evaluate(() => ({
    viewport: window.innerWidth,
    page: document.documentElement.scrollWidth,
  }));
  expect(dimensions.page).toBeLessThanOrEqual(dimensions.viewport + 1);

  await page.getByRole("button", { name: "打开导航" }).click();
  await expect(page.getByRole("navigation", { name: "工作区导航" })).toBeVisible();
  await page.getByRole("button", { name: "图像工作台", exact: true }).click();
  await expect(page.getByRole("heading", { name: "图像工作台" })).toBeVisible();

  await page.screenshot({
    path: testInfo.outputPath("mobile-dashboard.png"),
    fullPage: true,
  });
});

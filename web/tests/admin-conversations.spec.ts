import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("admin filters conversations and inspects messages, sources and handoffs", async ({
  page,
}) => {
  const admin = {
    id: "admin",
    name: "Quản trị MedCare",
    email: "admin@example.com",
    role: "ADMIN",
  };
  const id = "conv_history_example";
  const time = "2026-12-13T02:00:00Z";
  await page.route("**/api/auth/**", (route) =>
    route.fulfill({
      json: route.request().url().endsWith("/session")
        ? { user: admin }
        : admin,
    }),
  );
  await page.route("**/api/admin/conversations**", (route) => {
    const { pathname, searchParams } = new URL(route.request().url());
    if (pathname.endsWith("/messages")) {
      const offset = Number(searchParams.get("offset"));
      const message = {
        message_id: offset ? "d1" : "u1",
        role: offset ? "DOCTOR" : "USER",
        content: offset ? "Bác sĩ đã tiếp nhận." : "Tôi muốn gặp bác sĩ.",
        timestamp: time,
        doctor_id: offset ? "doctor-1" : null,
        processing_errors: [],
        retry_count: Number(!offset),
      };
      return route.fulfill({ json: { items: [message], total: 21 } });
    }
    if (pathname.endsWith("/handoffs"))
      return route.fulfill({
        json: {
          total: 1,
          items: [
            {
              case_id: "case-1",
              message_id: "u1",
              reason: "DANGER",
              status: "ACCEPTED",
              doctor_id: "doctor-1",
              created_at: time,
              accepted_at: time,
              resolved_at: null,
            },
          ],
        },
      });
    if (pathname.endsWith(id))
      return route.fulfill({
        json: {
          conversation_id: id,
          patient_id: "patient-1",
          patient_info: { age: 30 },
          medical_history: {},
          cases: [
            {
              case_id: "case-1",
              current: true,
              chief_complaint: "Đau đầu",
              workflow: { status: "CONSULTING" },
              risk_assessment: { level: "DANGEROUS", danger_signs: [] },
              present_illness: { onset: "Hôm qua" },
              clinical_data: {},
            },
          ],
          consultation: {
            status: "READY_FOR_REVIEW",
            summary: "Đánh giá đang được theo dõi.",
            safety_decision: "PASS",
            recommendations: [],
            sources: [
              {
                chunk_id: "chunk-1",
                source: "Hướng dẫn.pdf",
                pages: [4],
                heading_path: [],
              },
            ],
          },
        },
      });
    const matching =
      !searchParams.has("patient_id") ||
      searchParams.get("patient_id") === "patient-1";
    return route.fulfill({
      json: {
        items: matching
          ? [
              {
                conversation_id: id,
                patient_id: "patient-1",
                updated_at: time,
                message_count: 21,
                status: "CONSULTING",
                danger: true,
              },
            ]
          : [],
        total: matching ? 1 : 0,
      },
    });
  });
  await page.goto("/quan-tri/hoi-thoai");
  await page.getByLabel("Mã người dùng", { exact: true }).fill("patient-1");
  await page.getByLabel("Trạng thái ca hiện tại").selectOption("CONSULTING");
  await page.getByLabel("Có cảnh báo nguy hiểm").check();
  await page.getByRole("button", { name: "Lọc hội thoại" }).click();
  await expect(page).toHaveURL(
    /patient_id=patient-1.*status=CONSULTING.*danger=true/,
  );
  await page.getByRole("link", { name: id }).click();
  await expect(
    page.getByText("Tôi muốn gặp bác sĩ.", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Trang sau" }).click();
  await expect(
    page.getByText("Bác sĩ đã tiếp nhận.", { exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Thông tin & đánh giá" }).click();
  await expect(page.getByText("Hướng dẫn.pdf", { exact: false })).toBeVisible();
  await expect(page.getByText("Hôm qua", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Chuyển bác sĩ", exact: true }).click();
  await expect(page.getByText("Đã tiếp nhận", { exact: true })).toBeVisible();
  await expect(page.getByText("doctor-1", { exact: true })).toBeVisible();
  const audit = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(
    audit.violations.map(({ id, nodes }) => ({
      id,
      nodes: nodes.map((node) => node.target),
    })),
  ).toEqual([]);
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBe(true);
  await page.screenshot({
    path:
      "test-results/admin-conversation-" + test.info().project.name + ".png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "Về danh sách hội thoại" }).click();
  await expect(page.getByLabel("Mã người dùng", { exact: true })).toHaveValue(
    "patient-1",
  );
  await expect(page.getByLabel("Có cảnh báo nguy hiểm")).toBeChecked();
});

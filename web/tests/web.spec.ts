import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("core pages have accessible labels and contrast", async ({ page }) => {
  for (const path of ["/", "/dat-lich", "/tu-van", "/ho-so"]) {
    await page.goto(path);
    await page.getByRole("heading", { level: 1 }).waitFor();
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(
      result.violations.map((item) => ({
        id: item.id,
        nodes: item.nodes.map((node) => ({
          target: node.target,
          summary: node.failureSummary,
        })),
      })),
      path,
    ).toEqual([]);
  }
});

test("clinic navigation, search and responsive layout", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: /Chăm sóc từ/ }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(
      Array.from(document.images, (image) => {
        image.loading = "eager";
        return image.decode().catch(() => undefined);
      }),
    );
  });
  await page.screenshot({
    path: `test-results/home-${test.info().project.name}.png`,
    fullPage: true,
  });
  await page.goto("/bac-si?q=Hoài");
  await expect(
    page.getByRole("heading", { name: "BS. Nguyễn Hoài Linh" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "BS. Trần Quang Minh" }),
  ).toHaveCount(0);
  await page.getByLabel("Tìm kiếm").fill("không tồn tại");
  await expect(page.getByRole("status")).toContainText("Chưa có kết quả");
  expect(errors).toEqual([]);
});

test("booking survives reload, staff confirms, patient cancels", async ({
  page,
}) => {
  await page.goto("/dat-lich?doctor=linh");
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  if (tomorrow.getDay() === 0) tomorrow.setDate(tomorrow.getDate() + 1);
  const date = `${tomorrow.getFullYear()}-${String(tomorrow.getMonth() + 1).padStart(2, "0")}-${String(tomorrow.getDate()).padStart(2, "0")}`;
  await page.getByLabel("Ngày khám").fill(date);
  await page.getByText("08:00", { exact: true }).click();
  await page.getByLabel("Họ và tên").fill("Nguyễn Văn Test");
  await page.getByLabel("Số điện thoại").fill("0901234567");
  await page
    .getByLabel("Lý do khám")
    .fill("Tư vấn sức khỏe định kỳ — dữ liệu giả");
  await page.getByRole("button", { name: "Lưu yêu cầu đặt lịch" }).click();
  await expect(
    page.getByRole("heading", { name: "Đã lưu lịch hẹn demo" }),
  ).toBeVisible();
  await page.goto("/khong-gian-bac-si");
  await page.getByRole("button", { name: "Xác nhận demo" }).click();
  await expect(
    page.getByRole("cell", { name: "Đã xác nhận", exact: true }),
  ).toBeVisible();
  await page.goto("/lich-hen");
  await page.reload();
  await expect(page.getByText("Người khám: Nguyễn Văn Test")).toBeVisible();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Hủy lịch", exact: true }).click();
  await expect(page.locator(".appointment-card .badge")).toHaveText("Đã hủy");
});

test("chat uses backend contracts and completes consultation with sources", async ({
  page,
}) => {
  const messages: object[] = [];
  const current = () => ({
    conversation: {
      conversation_id: "conv_test",
      patient_id: "web_test",
      messages,
      clinical_state: {
        current_case_id: "case_test",
        cases: [
          {
            case_id: "case_test",
            chief_complaint: "đau đầu",
            response_mode: "AI_ACTIVE",
            risk_assessment: { level: "NOT_ASSESSED" },
            workflow: { status: "COLLECTING", next_action: "ASK_MORE" },
          },
        ],
      },
    },
  });
  await page.route("**/api/conversations**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path.endsWith("/consultation")) {
      messages.push({
        message_id: "ai_final",
        role: "AI",
        content: "Kết luận từ backend kiểm thử.",
        timestamp: new Date().toISOString(),
      });
      return route.fulfill({
        json: {
          status: "READY_FOR_REVIEW",
          purpose: "USER_CONCLUSION",
          draft_response: "Kết luận từ backend kiểm thử.",
          summary: "Kiểm thử",
          safety_check: { decision: "PASS" },
          rag_sources: [
            {
              chunk_id: "c1",
              source: "test-guide.md",
              pages: [12],
              heading_path: ["Đánh giá"],
            },
          ],
        },
      });
    }
    if (path.endsWith("/messages")) {
      const body = request.postDataJSON();
      expect(body.message_id).toBeTruthy();
      expect(body.content).toBe("Tôi bị đau đầu.");
      messages.push({
        message_id: body.message_id,
        role: "USER",
        content: body.content,
        timestamp: new Date().toISOString(),
      });
      messages.push({
        message_id: "ai_test",
        role: "AI",
        content: "Đã tiếp nhận dữ liệu từ API kiểm thử.",
        timestamp: new Date().toISOString(),
      });
      return route.fulfill({
        json: {
          session: current(),
          output: {
            status: "COMPLETED",
            next_action: "PASS_TO_AGENT_2",
            response_text: "Đã tiếp nhận dữ liệu từ API kiểm thử.",
          },
          processing_errors: [],
          user_notice: null,
        },
      });
    }
    return route.fulfill({
      status: request.method() === "POST" ? 201 : 200,
      json: current(),
    });
  });
  await page.goto("/tu-van");
  await page.getByLabel("Tin nhắn cho MedCare").fill("Tôi bị đau đầu.");
  await page.getByRole("button", { name: "Gửi tin nhắn" }).click();
  await expect(
    page.getByText("Đã tiếp nhận dữ liệu từ API kiểm thử."),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Tổng hợp thông tin & đánh giá" })
    .click();
  await expect(page.getByText("Kết luận từ backend kiểm thử.")).toBeVisible();
  await page.getByText("Nguồn tài liệu (1)").click();
  await expect(page.getByText("test-guide.md")).toBeVisible();
});

test("provider failure offers retry without losing danger warning", async ({
  page,
}) => {
  let retryCount = 0;
  const current = {
    conversation: {
      conversation_id: "conv_danger",
      patient_id: "p",
      messages: [],
      clinical_state: {
        current_case_id: "c",
        cases: [
          {
            case_id: "c",
            chief_complaint: "khó thở",
            response_mode: "AI_ACTIVE",
            risk_assessment: { level: "DANGEROUS" },
            workflow: {
              status: "WAITING_DOCTOR",
              next_action: "HANDOFF_DOCTOR",
            },
          },
        ],
      },
    },
  };
  await page.route("**/api/conversations**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path.endsWith("/retry")) {
      retryCount++;
      return route.fulfill({
        json: {
          session: current,
          output: {
            status: "COMPLETED",
            next_action: "ASK_MORE",
            response_text: "Tiếp tục thu thập",
          },
          processing_errors: [],
          user_notice: null,
        },
      });
    }
    if (path.endsWith("/messages"))
      return route.fulfill({
        json: {
          session: current,
          output: {
            status: "FAILED",
            next_action: null,
            response_text: null,
            risk: { result: "DANGEROUS" },
          },
          processing_errors: [
            {
              stage: "question",
              code: "PROVIDER",
              message: "Groq 429",
              retryable: true,
            },
          ],
          user_notice: "Chưa tạo được câu hỏi. Hãy thử lại.",
        },
      });
    return route.fulfill({
      status: request.method() === "POST" ? 201 : 200,
      json: current,
    });
  });
  await page.goto("/tu-van");
  await page.getByLabel("Tin nhắn cho MedCare").fill("Tôi khó thở.");
  await page.getByRole("button", { name: "Gửi tin nhắn" }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "Có dấu hiệu nguy hiểm" }),
  ).toBeVisible();
  await expect(page.getByLabel("Tin nhắn cho MedCare")).toBeDisabled();
  await page.getByRole("button", { name: "Thử xử lý lại lượt này" }).click();
  await expect(page.getByLabel("Tin nhắn cho MedCare")).toBeEnabled();
  await expect(
    page.getByText("Có dấu hiệu nguy hiểm — cần thăm khám trực tiếp."),
  ).toBeVisible();
  expect(retryCount).toBe(1);
});

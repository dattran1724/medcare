import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const patient = {
  id: "patient-test",
  name: "Nguyễn Văn Test",
  email: "test@example.com",
  role: "PATIENT",
};
test.beforeEach(async ({ page }) => {
  await page.route("**/api/auth/session", (route) =>
    route.fulfill({ json: { user: patient } }),
  );
  await page.route("**/api/clinic/catalog", (route) =>
    route.fulfill({
      json: {
        specialties: [
          {
            id: "general",
            name: "Nội tổng quát",
            price: 250000,
            description: "Dịch vụ kiểm thử",
            details: {
              audience: "Người trưởng thành.",
              visit_topics: ["Trao đổi triệu chứng"],
              topics: [
                {
                  id: "thuoc-hien-tai",
                  title: "Rà soát thuốc đang dùng",
                  summary: "Trao đổi về các thuốc hiện tại với bác sĩ.",
                  assessment: ["Đối chiếu thuốc theo đơn và thuốc tự mua."],
                  questions: ["Tôi nên mang theo những đơn thuốc nào?"],
                  preparation: ["Ghi tên và liều thuốc hiện tại"],
                  source_url:
                    "https://tamanhhospital.vn/chuyen-khoa/noi-tong-hop/",
                },
                {
                  id: "tai-kham",
                  title: "Tái khám nội khoa",
                  summary: "Trao đổi tình trạng sau lần khám trước.",
                  questions: ["Tôi nên theo dõi thêm điều gì?"],
                  preparation: ["Mang kết quả khám gần đây"],
                  source_url:
                    "https://tamanhhospital.vn/chuyen-khoa/noi-tong-hop/",
                },
              ],
              preparation: {
                items: [
                  "Ghi lại câu hỏi cho bác sĩ",
                  "Ghi tên và liều thuốc hiện tại",
                ],
              },
            },
          },
          {
            id: "bones",
            name: "Cơ xương khớp",
            price: null,
            description: "Thông tin chuyên khoa",
            details: {
              audience: "Người có vấn đề vận động.",
              visit_topics: ["Đau và hạn chế vận động"],
              preparation: { items: ["Mang phim chụp nếu có"] },
            },
          },
          {
            id: "pediatrics",
            name: "Nhi khoa",
            price: null,
            description: "Thông tin chuyên khoa",
          },
        ],
        doctors: [
          {
            id: "linh",
            specialty: "general",
            name: "Nguyễn Hoài Linh",
            title: "Bác sĩ",
            experience: "",
            description: "",
          },
          {
            id: "sample",
            specialty: "pediatrics",
            name: "Bác sĩ mẫu",
            title: "Nhi khoa",
            experience: "",
            description: "",
            is_sample: true,
            accepts_booking: false,
          },
          {
            id: "minh",
            specialty: "general",
            name: "Trần Quang Minh",
            title: "Bác sĩ",
            experience: "",
            description: "",
          },
        ],
        articles: [],
      },
    }),
  );
});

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
  await page.goto("/chuyen-khoa");
  await expect(
    page.getByRole("region", { name: "Danh sách chuyên khoa" }),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Xem chuyên khoa Nội tổng quát" })
    .click();
  await expect(page).toHaveURL(/\/chuyen-khoa\/general$/);
  await expect(page.getByText("Người trưởng thành.")).toBeVisible();
  await expect(
    page.getByRole("checkbox", { name: "Ghi tên và liều thuốc hiện tại" }),
  ).toHaveCount(1);
  await expect(
    page.getByRole("heading", { name: "Bác sĩ thường đánh giá" }),
  ).toBeVisible();
  await expect(
    page.getByText("Đối chiếu thuốc theo đơn và thuốc tự mua."),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Tài liệu y khoa tham khảo" }),
  ).toHaveAttribute(
    "href",
    "https://tamanhhospital.vn/chuyen-khoa/noi-tong-hop/",
  );
  await page.getByRole("button", { name: "Tái khám nội khoa" }).click();
  await expect(
    page.getByRole("heading", { name: "Bác sĩ thường đánh giá" }),
  ).toHaveCount(0);
  await expect(
    page.getByRole("checkbox", { name: "Mang kết quả khám gần đây" }),
  ).toBeVisible();
  await expect(
    page.getByRole("checkbox", { name: "Ghi tên và liều thuốc hiện tại" }),
  ).toHaveCount(0);
  await page.goto("/chuyen-khoa?q=ra%20soat");
  await expect(
    page.getByRole("link", { name: "Xem chuyên khoa Nội tổng quát" }),
  ).toHaveAttribute("href", "/chuyen-khoa/general?topic=thuoc-hien-tai");
  await page
    .getByRole("link", { name: "Xem chuyên khoa Nội tổng quát" })
    .click();
  await expect(page.getByText("Ghi tên và liều thuốc hiện tại")).toBeVisible();
  const prep = page.getByRole("region", { name: "Rà soát thuốc đang dùng" });
  const item = prep.getByRole("checkbox", {
    name: "Ghi tên và liều thuốc hiện tại",
  });
  await item.check();
  await expect(prep.getByRole("status")).toHaveText("Đã chuẩn bị 1/1 mục");
  await expect(
    prep.getByRole("link", { name: "Tải phiếu chuẩn bị" }),
  ).toHaveCount(0);
  const details = page.locator(".clinic-specialty-booking");
  await expect(details.getByText("Nội dung đã chọn:")).toHaveCount(0);
  await expect(details).toContainText(/250.000/);
  await expect(
    details.getByRole("link", { name: "Xem lịch khám" }),
  ).toHaveAttribute("href", "/dat-lich?specialty=general&topic=thuoc-hien-tai");
  await expect(
    details.getByRole("link", { name: "Xem bác sĩ" }),
  ).toHaveAttribute("href", "/bac-si?specialty=general");
  await details.getByRole("link", { name: "Xem lịch khám" }).click();
  await expect(page.getByLabel("Lý do khám")).toHaveValue(
    "Rà soát thuốc đang dùng",
  );
  await page.goto("/chuyen-khoa/bones");
  await expect(
    page.getByRole("checkbox", { name: "Mang phim chụp nếu có" }),
  ).toBeVisible();
  await expect(details).toContainText("Chuyên khoa chưa công bố lịch khám.");
  await expect(details.getByRole("link")).toHaveCount(0);
  await page.goto("/chuyen-khoa/pediatrics");
  await expect(
    details.getByRole("link", { name: "Xem hồ sơ bác sĩ" }),
  ).toHaveAttribute("href", "/bac-si?specialty=pediatrics");
  await expect(
    details.getByRole("link", { name: "Xem lịch khám" }),
  ).toHaveCount(0);
  await page.goto("/bac-si?q=Hoai");
  await expect(
    page.getByRole("heading", { name: "BS. Nguyễn Hoài Linh" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "BS. Trần Quang Minh" }),
  ).toHaveCount(0);
  await page.getByLabel("Tìm kiếm").fill("không tồn tại");
  await expect(page.getByRole("status")).toContainText("Chưa có kết quả");

  await page.route("**/api/clinic/catalog", (route) =>
    route.fulfill({
      json: {
        specialties: [],
        doctors: [],
        articles: [
          {
            id: "chuan-bi-buoi-kham",
            title: "Chuẩn bị buổi khám",
            category: "Đi khám",
            excerpt: "Những điều cần mang theo.",
            paragraphs: ["Ghi lại câu hỏi của bạn."],
          },
          {
            id: "rua-tay",
            title: "Rửa tay đúng lúc",
            category: "Phòng bệnh",
            excerpt: "Một thói quen hằng ngày.",
            paragraphs: ["Rửa tay bằng xà phòng và nước sạch."],
            source_url: "https://www.cdc.gov/clean-hands/about/index.html",
          },
        ],
      },
    }),
  );
  await page.goto("/cam-nang");
  await expect(page.getByText("Đọc bài viết", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Phòng bệnh" }).click();
  await expect(
    page.getByRole("button", { name: "Phòng bệnh" }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(
    page.getByRole("heading", { name: "Chuẩn bị buổi khám" }),
  ).toHaveCount(0);
  await page.getByRole("link", { name: /Rửa tay đúng lúc/ }).click();
  await expect(
    page.getByRole("link", { name: "Đọc nguồn tham khảo" }),
  ).toHaveAttribute("href", "https://www.cdc.gov/clean-hands/about/index.html");
  expect(errors).toEqual([]);
});

test("account dropdown closes outside and restores focus on Escape", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/^Medcare/);
  const trigger = page.getByRole("button", { name: /Mở tài khoản của/ });
  const panel = page.locator("#account-panel");
  await trigger.click();
  await expect(
    panel.getByRole("link", { name: "Hồ sơ của bạn" }),
  ).toBeVisible();
  await page.getByRole("heading", { name: "Thông tin phòng khám" }).click();
  await expect(panel).toBeHidden();

  await trigger.click();
  const appointments = panel.getByRole("link", { name: "Lịch hẹn của tôi" });
  await appointments.focus();
  await appointments.press("Escape");
  await expect(panel).toBeHidden();
  await expect(trigger).toBeFocused();
});

test("demo appointment uses labeled slots and sample patient details", async ({
  page,
}) => {
  await page.route("**/api/clinic/catalog", (route) =>
    route.fulfill({
      json: {
        specialties: [
          {
            id: "general",
            name: "Nội tổng quát",
            description: "Khám tổng quát",
            price: null,
          },
        ],
        doctors: [
          {
            id: "mau-an",
            specialty: "general",
            name: "Nguyễn Hoài An",
            title: "Nội tổng quát",
            description: "",
            experience: "",
            is_sample: true,
            accepts_booking: true,
            is_demo_booking: true,
            demo_days: [1, 3, 5],
          },
        ],
        articles: [],
      },
    }),
  );
  await page.route("**/api/appointments**", (route) => {
    const request = route.request();
    if (request.method() === "GET")
      return route.fulfill({ json: { times: ["08:30"] } });
    const body = request.postDataJSON();
    expect(body).toMatchObject({
      demo: true,
      name: "Người khám thử nghiệm",
      phone: "0900000000",
    });
    return route.fulfill({
      status: 201,
      json: {
        ...body,
        id: "demo",
        status: "PENDING",
        is_demo: true,
        specialty_name: "Nội tổng quát",
        doctor_name: "Nguyễn Hoài An",
      },
    });
  });
  await page.goto("/chuyen-khoa/general");
  const booking = page.locator(".clinic-specialty-booking");
  await expect(
    booking.getByRole("link", { name: "Xem hồ sơ bác sĩ" }),
  ).toBeVisible();
  await expect(booking.getByText("Lịch mô phỏng của đồ án.")).toHaveCount(0);
  await booking.getByRole("link", { name: "Đặt lịch", exact: true }).click();
  await expect(page.getByText(/Lịch thử nghiệm của đồ án/)).toBeVisible();
  await expect(page.getByLabel("Số điện thoại")).toHaveCount(0);
  await page.getByRole("button", { name: "08:30", exact: true }).click();
  await page.getByRole("button", { name: "Tạo lịch thử nghiệm" }).click();
  await expect(
    page.getByRole("heading", { name: "Đã tạo lịch thử nghiệm" }),
  ).toBeVisible();
});

test("booking survives reload, patient cannot access doctor workspace and can cancel", async ({
  page,
}) => {
  type Booking = { date: string; name: string; status: string };
  let record: Booking | null = null;
  await page.route("**/api/appointments**", (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path.endsWith("/availability"))
      return route.fulfill({ json: { times: ["08:00"] } });
    if (path.endsWith("/cancel") && record) {
      record = { ...record, status: "CANCELLED" };
      return route.fulfill({ json: record });
    }
    if (request.method() === "POST") {
      const input = request.postDataJSON();
      expect(input.doctor).toBe("linh");
      expect(input.request_id).toBeTruthy();
      expect(input).not.toHaveProperty("accountId");
      record = {
        ...input,
        id: "a1",
        status: "PENDING",
        doctor_name: "Nguyễn Hoài Linh",
        specialty_name: "Nội tổng quát",
      };
      return route.fulfill({ status: 201, json: record });
    }
    return route.fulfill({
      json: { items: record ? [record] : [], total: record ? 1 : 0 },
    });
  });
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
  await page.getByRole("button", { name: "Gửi yêu cầu đặt lịch" }).click();
  await expect(
    page.getByRole("heading", { name: "Đã gửi yêu cầu đặt lịch" }),
  ).toBeVisible();
  await page.goto("/khong-gian-bac-si");
  await expect(
    page.getByRole("heading", { name: "Trang dành cho tài khoản bác sĩ" }),
  ).toBeVisible();
  await page.goto("/lich-hen");
  await page.reload();
  await expect(page.getByText("Người khám: Nguyễn Văn Test")).toBeVisible();
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Hủy lịch", exact: true }).click();
  await expect(page.locator(".appointment-card .badge")).toHaveText("Đã hủy");
  expect(
    await page.evaluate(() => JSON.stringify(sessionStorage)),
  ).not.toContain("0901234567");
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
    if (path.endsWith("/conversations") && request.method() === "GET") {
      const items = messages.length
        ? [{ id: "conv_test", title: "Hội thoại đã lưu" }]
        : [];
      return route.fulfill({ json: { items, total: items.length } });
    }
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
  await page.getByLabel("Tin nhắn cho Medcare").fill("Tôi bị đau đầu.");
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
  await page.goto("/tu-van");
  await page.getByRole("button", { name: "Hội thoại đã lưu" }).click();
  await expect(page).toHaveURL(/id=conv_test/);
  await expect(page.getByText("Kết luận từ backend kiểm thử.")).toBeVisible();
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
    if (path.endsWith("/conversations") && request.method() === "GET")
      return route.fulfill({ json: { items: [], total: 0 } });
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
  await page.getByLabel("Tin nhắn cho Medcare").fill("Tôi khó thở.");
  await page.getByRole("button", { name: "Gửi tin nhắn" }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "Có dấu hiệu nguy hiểm" }),
  ).toBeVisible();
  await expect(page.getByLabel("Tin nhắn cho Medcare")).toBeDisabled();
  await page.getByRole("button", { name: "Thử xử lý lại lượt này" }).click();
  await expect(page.getByLabel("Tin nhắn cho Medcare")).toBeEnabled();
  await expect(
    page.getByText("Có dấu hiệu nguy hiểm — cần thăm khám trực tiếp."),
  ).toBeVisible();
  expect(retryCount).toBe(1);
});

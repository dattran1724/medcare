import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

for (const danger of [false, true]) {
  test(
    "doctor and patient share the case through handoff — " +
      (danger ? "danger" : "patient request"),
    async ({ page, browser }) => {
      test.setTimeout(70000);
      const patientPage = await browser.newPage({
        baseURL: test.info().project.use.baseURL,
      });
      const doctor = {
        id: "doctor-1",
        name: "Bác sĩ An",
        email: "doctor@example.com",
        role: "DOCTOR",
      };
      const patient = {
        id: "patient-1",
        name: "Người dùng",
        email: "patient@example.com",
        role: "PATIENT",
      };
      const id = "conv_doctor";
      const caseId = "case_doctor";
      const root = "/khong-gian-bac-si";
      const summary = "Người bệnh đã trao đổi về triệu chứng.";
      const time = "2026-12-13T02:00:00Z";
      const warning =
        "Bạn đang có dấu hiệu nguy hiểm nên cần được thăm khám trực tiếp.";
      const fields = {
        summary,
        conclusion: null,
        instructions: null,
        follow_up: null,
      };
      let status = "PENDING";
      let riskActive = danger;
      let workflow = "WAITING_DOCTOR";
      let handoff: object | null = null;
      let draftVersion = 0;
      let draftId = 0;
      const messages = [
        {
          message_id: "m1",
          role: "USER",
          content: "Tin nhắn ban đầu của người bệnh.",
          timestamp: time,
        },
        {
          message_id: "m2",
          role: "AI",
          content: "Yêu cầu đã được tiếp nhận.",
          timestamp: time,
        },
      ];
      const snapshot = () => ({
        conversation: {
          conversation_id: id,
          patient_id: patient.id,
          messages,
          clinical_state: {
            current_case_id: caseId,
            cases: [
              {
                case_id: caseId,
                chief_complaint: "Đau đầu",
                active_doctor_id: status === "ACCEPTED" ? doctor.id : null,
                response_mode:
                  status === "ACCEPTED" ? "DOCTOR_ACTIVE" : "AI_ACTIVE",
                risk_assessment: {
                  level: riskActive ? "DANGEROUS" : "NOT_ASSESSED",
                  danger_signs: riskActive ? ["Dấu hiệu thử nghiệm"] : [],
                },
                workflow: { status: workflow, next_action: null },
                doctor_handoff: handoff,
              },
            ],
          },
        },
      });
      await page.route("**/api/auth/**", (route) =>
        route.fulfill({
          json: route.request().url().endsWith("/session")
            ? { user: doctor }
            : doctor,
        }),
      );
      await patientPage.route("**/api/auth/session", (route) =>
        route.fulfill({ json: { user: patient } }),
      );
      await patientPage.route("**/api/conversations/**", (route) => {
        const request = route.request();
        if (request.method() === "GET")
          return route.fulfill({ json: snapshot() });
        const body = request.postDataJSON();
        messages.push({
          message_id: body.message_id,
          role: "USER",
          content: body.content,
          timestamp: time,
        });
        const noReply = status === "ACCEPTED";
        if (danger && body.content === "Tôi có thêm thông tin.")
          riskActive = true;
        const response = noReply
          ? null
          : (danger ? warning + " " : "") + "AI đã ghi nhận thông tin.";
        if (response)
          messages.push({
            message_id: "ai-" + messages.length,
            role: "AI",
            content: response,
            timestamp: time,
          });
        return route.fulfill({
          json: {
            session: snapshot(),
            processing_errors: noReply
              ? [
                  {
                    stage: "risk",
                    code: "TIMEOUT",
                    message: "Synthetic screening error",
                    retryable: true,
                  },
                ]
              : [],
            user_notice: null,
            output: {
              status: noReply ? "NO_REPLY" : "COMPLETED",
              response_text: response,
              next_action: null,
              risk: { result: riskActive ? "DANGEROUS" : "SAFE" },
            },
          },
        });
      });
      await page.route("**/api/doctor/**", (route) => {
        const request = route.request();
        const url = new URL(request.url());
        const path = url.pathname;
        if (path.endsWith("/notifications")) {
          const items =
            url.searchParams.get("status") === status
              ? [
                  {
                    conversation_id: id,
                    case_id: caseId,
                    patient_id: patient.id,
                    patient: { name: patient.name, age: 37 },
                    message_id: "m1",
                    reason: danger ? "DANGER" : "USER_REQUEST",
                    status,
                    created_at: time,
                    doctor_id: status === "PENDING" ? null : doctor.id,
                    accepted_at: status === "PENDING" ? null : time,
                    resolved_at: status === "RESOLVED" ? time : null,
                  },
                ]
              : [];
          return route.fulfill({ json: { items, total: items.length } });
        }
        if (path.endsWith("/summary"))
          return route.fulfill({
            json: {
              summary,
              confirmed_findings: [],
              uncertainties: messages.some(
                (message) =>
                  message.content === "Tin nhắn trực tiếp của người bệnh.",
              )
                ? ["Nhiệt độ: Chưa ghi nhận số đo."]
                : [],
              risk_level: riskActive ? "DANGEROUS" : null,
              patient: { name: patient.name, age: 37 },
            },
          });
        if (path.endsWith("/health-profile")) {
          expect(status).toBe("ACCEPTED");
          return route.fulfill({
            json: {
              profile: {
                name: patient.name,
                birth_date: null,
                sex: null,
                conditions: "",
                allergies: "Thông tin dị ứng thử nghiệm",
                medications: "",
              },
              recent_visits: [],
            },
          });
        }
        if (request.method() === "GET") {
          expect(url.searchParams.get("case_id")).toBe(caseId);
          return status === "PENDING"
            ? route.fulfill({ status: 404, json: { detail: "Case is queued" } })
            : route.fulfill({ json: snapshot() });
        }
        if (path.endsWith("/accept")) {
          status = "ACCEPTED";
          workflow = "CONSULTING";
          return route.fulfill({ json: snapshot() });
        }
        if (path.endsWith("/clear-danger")) {
          expect(status).toBe("ACCEPTED");
          expect(request.postDataJSON().latest_message_id).toBe(
            messages.at(-1)?.message_id,
          );
          riskActive = false;
          return route.fulfill({ json: snapshot() });
        }
        if (path.endsWith("/messages")) {
          const message = {
            ...request.postDataJSON(),
            role: "DOCTOR",
            timestamp: time,
          };
          messages.push(message);
          return route.fulfill({ json: message });
        }
        if (path.endsWith("/handoff-draft")) {
          draftVersion = messages.length;
          return route.fulfill({
            json: { draft_id: "draft-" + ++draftId, content: fields },
          });
        }
        if (path.endsWith("/handoff")) {
          if (draftVersion !== messages.length)
            return route.fulfill({
              status: 409,
              json: { detail: "Session changed" },
            });
          const body = request.postDataJSON();
          expect(body.action).toBe("RETURN_TO_AI");
          expect(body.content.conclusion).toBe("Bác sĩ đã kiểm tra hội thoại.");
          handoff = {
            ...body.content,
            action: body.action,
            confirmed_at: time,
          };
          status = "RESOLVED";
          workflow = "COLLECTING";
          messages.push({
            message_id: "handoff_test",
            role: "SYSTEM",
            content: `Doctor ${doctor.id} confirmed RETURN_TO_AI for ${caseId}.`,
            timestamp: time,
          });
          return route.fulfill({ json: snapshot() });
        }
        return route.fulfill({ status: 404, json: {} });
      });
      async function patientSend(text: string) {
        await patientPage.locator("#chat-input").fill(text);
        await patientPage
          .getByRole("button", { name: "Gửi tin nhắn", exact: true })
          .click();
        await expect(
          patientPage
            .getByRole("log", { name: "Tin nhắn" })
            .getByText(text, { exact: true }),
        ).toBeVisible();
      }
      try {
        await patientPage.goto("/tu-van?id=" + id);
        await patientSend("Tôi bổ sung trong lúc chờ.");
        await expect(
          patientPage.getByText(/AI đã ghi nhận thông tin/),
        ).toBeVisible();
        await page.goto(root);
        await expect(
          page.getByText("Người dùng · 37 tuổi", { exact: true }),
        ).toBeVisible();
        await expect(
          page.locator(".site-header, .site-footer, .floating-chat"),
        ).toHaveCount(0);
        const healthButton = page.getByRole("button", {
          name: "Xem hồ sơ sức khỏe",
        });
        const chatTab = page.getByRole("tab", { name: "Trao đổi" });
        const profileTab = page.getByRole("tab", { name: "Hồ sơ" });
        const conclusionTab = page.getByRole("tab", { name: "Kết luận" });
        const takeCase = page.getByRole("button", {
          name: "Tiếp nhận",
          exact: true,
        });
        await expect(takeCase).toBeVisible();
        if (danger) {
          await expect(
            page.getByRole("link", { name: /Có cảnh báo nguy hiểm/ }),
          ).toBeVisible();
          await takeCase.click();
          await expect(page).toHaveURL(root + "/ca/" + id + "/" + caseId);
        } else {
          await page
            .getByRole("link", { name: /Người dùng yêu cầu gặp bác sĩ/ })
            .click();
          await expect(page.getByText(summary, { exact: true })).toBeVisible();
          await expect(healthButton).toHaveCount(0);
          await expect(
            page.getByText("Tin nhắn ban đầu của người bệnh."),
          ).toHaveCount(0);
          await page
            .getByRole("button", { name: "Nhận ca", exact: true })
            .click();
        }
        await expect(
          page.getByText("Người dùng · 37 tuổi", { exact: true }),
        ).toBeVisible();
        await expect(page.getByText(/Mã ca/)).toHaveCount(0);
        await expect(chatTab).toHaveAttribute("aria-selected", "true");
        const viewport = page.viewportSize()!;
        const history = page.getByRole("list", { name: "Lịch sử trao đổi" });
        const composer = page.getByLabel("Tin nhắn cho người bệnh");
        await page.setViewportSize({ ...viewport, height: 700 });
        await expect(
          page.getByRole("tabpanel", { name: "Trao đổi" }),
        ).toBeInViewport({ ratio: 0.99 });
        await expect(
          page.getByRole("textbox", { name: "Tin nhắn cho người bệnh" }),
        ).toBeInViewport({ ratio: 1 });
        await expect(
          page.getByRole("button", { name: "Gửi tin nhắn", exact: true }),
        ).toBeInViewport({ ratio: 1 });
        expect(await page.evaluate(() => window.scrollY)).toBe(0);
        expect((await history.boundingBox())?.height).toBeGreaterThanOrEqual(
          420,
        );
        if (danger) {
          const details = page.getByText("Xem chi tiết sàng lọc", {
            exact: true,
          });
          await details.click();
          await expect(page.getByText("Dấu hiệu thử nghiệm")).toBeVisible();
          await details.click();
          await composer.fill("Dòng thứ nhất.\nDòng thứ hai.\nDòng thứ ba.");
          const expanded = (await composer.boundingBox())!.height;
          await composer.clear();
          expect(expanded).toBeGreaterThan(
            (await composer.boundingBox())!.height,
          );
          messages.push(
            ...Array.from({ length: 12 }, (_, index) => ({
              message_id: "history_" + index,
              role: "USER",
              content: "Thông tin bổ sung số " + (index + 1),
              timestamp: time,
            })),
          );
          await page.getByLabel("Thao tác với ca", { exact: true }).click();
          await page.getByRole("button", { name: "Làm mới ca" }).click();
          await expect(
            page.getByText("Thông tin bổ sung số 12"),
          ).toBeInViewport();
          await history.evaluate((element) => (element.scrollTop = 0));
          const latest = page.getByRole("button", { name: "Về tin mới nhất" });
          await expect(latest).toBeVisible();
          await latest.click();
          await expect(
            page.getByText("Thông tin bổ sung số 12"),
          ).toBeInViewport();
          await expect(latest).toBeHidden();
          if (viewport.width < 620) {
            await page.setViewportSize({ ...viewport, height: 460 });
            await expect(composer).toBeInViewport({ ratio: 1 });
            await expect(
              page.getByRole("button", { name: "Gửi tin nhắn", exact: true }),
            ).toBeInViewport({ ratio: 1 });
            expect(
              await page.evaluate(
                () => document.documentElement.scrollWidth <= innerWidth,
              ),
            ).toBe(true);
          }
        }
        await page.setViewportSize(viewport);
        await chatTab.press("ArrowRight");
        await expect(profileTab).toBeFocused();
        await expect(profileTab).toHaveAttribute("aria-selected", "true");
        await expect(page.getByLabel("Tin nhắn cho người bệnh")).toBeHidden();
        await healthButton.click();
        await expect(
          page.getByText("Thông tin dị ứng thử nghiệm"),
        ).toBeVisible();
        await chatTab.click();
        await patientPage.bringToFront();
        await expect(
          patientPage.getByPlaceholder("Nhắn tin cho bác sĩ…"),
        ).toBeEnabled();
        await expect(
          patientPage.locator(".danger-banner, .message-danger"),
        ).toHaveCount(0);
        await patientSend("Tin nhắn trực tiếp của người bệnh.");
        await expect(patientPage.locator(".danger-banner")).toHaveCount(0);
        await expect(patientPage.locator("#chat-input")).toBeEnabled();
        await patientPage.reload();
        await expect(
          patientPage.getByPlaceholder("Nhắn tin cho bác sĩ…"),
        ).toBeEnabled();
        await expect(
          patientPage.getByText("Tin nhắn cuối chưa có phản hồi.", {
            exact: false,
          }),
        ).toHaveCount(0);
        await page.bringToFront();
        await expect(
          page.getByText("Tin nhắn trực tiếp của người bệnh.", { exact: true }),
        ).toBeVisible();
        await profileTab.click();
        await expect(
          page.getByText("Nhiệt độ: Chưa ghi nhận số đo.", { exact: true }),
        ).toBeVisible();
        const sizes = await page
          .locator(".doctor-summary")
          .evaluate((panel) =>
            [panel.querySelector("p"), panel.querySelector("li")].map(
              (item) => getComputedStyle(item!).fontSize,
            ),
          );
        expect(sizes[0]).toBe(sizes[1]);
        await chatTab.click();
        if (danger) {
          page.once("dialog", (dialog) => dialog.accept());
          await page
            .getByRole("button", { name: "Tắt cảnh báo", exact: true })
            .click();
          await expect(
            page.getByText("Đã tắt cảnh báo. Bạn vẫn đang phụ trách ca này."),
          ).toBeVisible();
          await expect(page.locator(".doctor-warning")).toHaveCount(0);
        }
        await page
          .getByLabel("Tin nhắn cho người bệnh")
          .fill("Bác sĩ đang trao đổi với bạn.");
        await page
          .getByRole("button", { name: "Gửi tin nhắn", exact: true })
          .click();
        await patientPage.bringToFront();
        await expect(
          patientPage.getByText("Bác sĩ đang trao đổi với bạn.", {
            exact: true,
          }),
        ).toBeVisible();
        await page.bringToFront();
        await conclusionTab.click();
        await page
          .getByRole("button", { name: "Duyệt bàn giao", exact: true })
          .click();
        await page
          .getByLabel("Theo dõi", { exact: true })
          .fill("Giữ nội dung khi đổi tab.");
        await chatTab.click();
        await expect(page.getByLabel("Theo dõi", { exact: true })).toBeHidden();
        await conclusionTab.click();
        await expect(page.getByLabel("Theo dõi", { exact: true })).toHaveValue(
          "Giữ nội dung khi đổi tab.",
        );
        if (danger) {
          await patientPage.bringToFront();
          await patientSend("Tôi có thêm thông tin.");
          await page.bringToFront();
          await page
            .getByRole("button", { name: "Xác nhận trả về AI", exact: true })
            .click();
          await expect(page.getByRole("alert")).toContainText(
            "Hãy tạo bản nháp mới",
          );
          await page
            .getByRole("button", { name: "Tạo bản nháp mới", exact: true })
            .click();
        } else {
          const violations = (
            await new AxeBuilder({ page })
              .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
              .analyze()
          ).violations;
          expect(violations.map((item) => item.id)).toEqual([]);
          expect(
            await page.evaluate(
              () => document.documentElement.scrollWidth <= innerWidth,
            ),
          ).toBe(true);
        }
        await page
          .getByRole("textbox", { name: "Kết luận", exact: true })
          .fill("Bác sĩ đã kiểm tra hội thoại.");
        await page
          .getByRole("button", { name: "Xác nhận trả về AI", exact: true })
          .click();
        await expect(
          page.getByRole("heading", { name: "Bàn giao đã xác nhận" }),
        ).toBeVisible();
        await expect(conclusionTab).toHaveAttribute("aria-selected", "true");
        await chatTab.click();
        await expect(
          page.getByRole("tabpanel", { name: "Trao đổi" }),
        ).toBeInViewport({ ratio: 0.99 });
        await expect(
          page.getByRole("textbox", { name: "Tin nhắn cho người bệnh" }),
        ).toHaveCount(0);
        await expect(
          page.getByText("Bác sĩ đã trả hội thoại về AI."),
        ).toBeVisible();
        await expect(
          page.getByRole("heading", { name: "Hồ sơ sức khỏe người bệnh" }),
        ).toHaveCount(0);
        await patientPage.bringToFront();
        await expect(
          patientPage.getByPlaceholder(
            "Chia sẻ triệu chứng hoặc câu hỏi của bạn…",
          ),
        ).toBeEnabled();
        if (danger)
          await expect(patientPage.locator(".danger-banner")).toBeVisible();
        await page.getByRole("link", { name: "Về hàng đợi" }).click();
        await page
          .getByRole("link", { name: "Ca đã xử lý", exact: true })
          .click();
        await expect(
          page.getByRole("link", { name: /Người dùng · 37 tuổi/ }),
        ).toBeVisible();
      } finally {
        await patientPage.close();
      }
    },
  );
}

test("doctor sees the assigned appointment and confirms it", async ({
  page,
}) => {
  const user = {
    id: "doctor-1",
    name: "Bác sĩ An",
    role: "DOCTOR",
    email: "doctor@example.com",
  };
  await page.route("**/api/auth/**", (route) =>
    route.fulfill({
      json: route.request().url().endsWith("/doctor-access") ? user : { user },
    }),
  );
  const appointment = {
    id: "booking-doctor",
    name: "Người khám thử",
    phone: "0901234567",
    specialty_name: "Nội tổng quát",
    doctor_name: "An",
    date: "2099-04-03",
    time: "09:00",
    reason: "",
    status: "PENDING",
  };
  await page.route("**/api/appointments**", (route) => {
    if (route.request().method() === "POST") {
      expect(new URL(route.request().url()).pathname).toBe(
        "/api/appointments/booking-doctor/confirm",
      );
      appointment.status = "CONFIRMED";
      return route.fulfill({ json: appointment });
    }
    return route.fulfill({ json: { items: [appointment], total: 1 } });
  });
  await page.goto("/khong-gian-bac-si/lich-hen");
  await expect(
    page.getByRole("heading", { name: "Lịch hẹn phụ trách" }),
  ).toBeVisible();
  await expect(page.getByText("Người khám: Người khám thử")).toBeVisible();
  await page.getByRole("button", { name: "Xác nhận", exact: true }).click();
  await expect(page.locator(".appointment-card .badge")).toHaveText(
    "Đã xác nhận",
  );
});

import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("registration validates password confirmation then logs in patient", async ({
  page,
}) => {
  let registered = false;
  const user = {
    id: "patient-one",
    name: "Lê Thanh An",
    email: "an@example.com",
    role: "PATIENT",
  };
  let profile = {
    name: user.name,
    email: user.email,
    birth_date: null,
    sex: null,
    phone: "",
    revision: 0,
    conditions: "",
    allergies: "",
    medications: "",
  };
  const session = () => ({
    user: registered ? user : null,
    requires_profile_completion: registered && !profile.birth_date,
  });
  await page.route("**/api/health-profile", (route) => {
    if (route.request().method() === "PUT") {
      const body = route.request().postDataJSON();
      expect(body).toMatchObject({
        birth_date: "1996-03-15",
        sex: "female",
        phone: "0901234567",
      });
      profile = { ...profile, ...body, revision: 1 };
    }
    return route.fulfill({ json: profile });
  });
  await page.route("**/api/appointments?**", (route) =>
    route.fulfill({ json: { items: [], total: 0 } }),
  );
  await page.route("**/api/auth/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/register")) {
      const body = route.request().postDataJSON();
      expect(body).not.toHaveProperty("role");
      expect(body.name).toBe(user.name);
      expect(body).not.toHaveProperty("confirmPassword");
      registered = true;
      return route.fulfill({ status: 201, json: session() });
    }
    return route.fulfill({ json: session() });
  });
  await page.goto("/dang-ky");
  await page.getByLabel("Họ và tên", { exact: true }).fill(user.name);
  await page.getByLabel("Email", { exact: true }).fill(user.email);
  await page.getByLabel("Mật khẩu", { exact: true }).fill("ExampleOnly123!");
  await page
    .getByLabel("Nhập lại mật khẩu", { exact: true })
    .fill("NotMatching123!");
  await page
    .getByRole("button", { name: "Tạo tài khoản", exact: true })
    .click();
  await expect(page.getByRole("alert")).toHaveText(
    "Mật khẩu nhập lại chưa khớp.",
  );
  expect(registered).toBe(false);
  await page
    .getByLabel("Nhập lại mật khẩu", { exact: true })
    .fill("ExampleOnly123!");
  await page
    .getByRole("button", { name: "Tạo tài khoản", exact: true })
    .click();
  await expect(page).toHaveURL(/\/ho-so$/);
  await expect(
    page.getByRole("heading", { name: "Hồ sơ sức khỏe", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Thông tin cá nhân" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Thông tin sức khỏe tự khai" }),
  ).toHaveCount(0);
  await expect(page.getByLabel("Ngày sinh")).toHaveAttribute("required", "");
  await expect(page.getByLabel("Số điện thoại")).toHaveAttribute(
    "required",
    "",
  );
  await expect(page.getByLabel("Giới tính")).toHaveAttribute("required", "");
  await page.goto("/lich-hen");
  await expect(page).toHaveURL(/\/ho-so\?next=/);
  await page.getByLabel("Ngày sinh").fill("1996-03-15");
  await page.getByLabel("Số điện thoại").fill("0901234567");
  await page.getByLabel("Giới tính").selectOption("female");
  await page.getByRole("button", { name: "Lưu và tiếp tục" }).click();
  await expect(page).toHaveURL(/\/lich-hen$/);
  await page.reload();
  await expect(page).toHaveURL(/\/lich-hen$/);
  const storage = await page.evaluate(() => JSON.stringify(sessionStorage));
  expect(storage).not.toContain("ExampleOnly123!");
});

test("patient saves the profile to the API and opens a sourced consultation", async ({
  page,
}) => {
  const user = {
    id: "profile-patient",
    name: "Người dùng MedCare",
    email: "profile@example.com",
    role: "PATIENT",
  };
  let profile = {
    name: user.name,
    email: user.email,
    phone: "0901234567",
    sex: "female",
    birth_date: "1996-03-15",
    conditions: "",
    medications: "",
    allergies: "",
    revision: 0,
  };
  await page.route("**/api/auth/session", (route) =>
    route.fulfill({ json: { user } }),
  );
  await page.route("**/api/health-profile", (route) => {
    if (route.request().method() === "PUT") {
      const body = route.request().postDataJSON();
      expect(body).not.toHaveProperty("email");
      expect(body.revision).toBe(profile.revision);
      profile = { ...profile, ...body, revision: profile.revision + 1 };
    }
    return route.fulfill({ json: profile });
  });
  await page.route("**/api/health-profile/history?**", (route) =>
    route.fulfill({
      json: {
        total_conversations: 1,
        visits: [
          {
            conversation_id: "conv_profile",
            case_id: "case_profile",
            complaint: "Đau đầu",
            workflow_status: "COMPLETED",
            activity_at: "2026-12-12T10:00:00Z",
            facts: [],
            doctor_review: null,
            assessment: {
              text: "Đánh giá đã gửi trong hội thoại thử nghiệm.",
              sources: [
                {
                  chunk_id: "c1",
                  source: "Tài liệu thử nghiệm",
                  pages: [8],
                  heading_path: ["Theo dõi"],
                },
              ],
            },
          },
        ],
      },
    }),
  );
  await page.goto("/ho-so");
  await page.getByLabel("Dị ứng đã biết").fill("Dữ liệu thử nghiệm");
  await page.getByRole("button", { name: "Lưu hồ sơ", exact: true }).click();
  await expect(page.getByText("Đã lưu hồ sơ sức khỏe.")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Dị ứng đã biết")).toHaveValue(
    "Dữ liệu thử nghiệm",
  );
  await page.getByText("Đau đầu", { exact: true }).click();
  await expect(
    page.getByText("Đánh giá đã gửi trong hội thoại thử nghiệm."),
  ).toBeVisible();
  await expect(
    page.getByText("Tài liệu thử nghiệm · Trang 8 · Theo dõi"),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Mở hội thoại" }),
  ).toHaveAttribute("href", "/tu-van?id=conv_profile");
  expect(
    await page.evaluate(() => JSON.stringify(sessionStorage)),
  ).not.toContain("Dữ liệu thử nghiệm");
});

test("doctor login, refresh and logout use server role", async ({ page }) => {
  let loggedIn = false;
  const user = {
    id: "doctor-one",
    name: "Bác sĩ Minh",
    email: "doctor@example.com",
    role: "DOCTOR",
  };
  await page.route("**/api/doctor/notifications?*", (route) =>
    route.fulfill({ json: { items: [], total: 0 } }),
  );
  await page.route("**/api/auth/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("/login")) {
      expect(route.request().postDataJSON()).not.toHaveProperty("role");
      loggedIn = true;
      return route.fulfill({ json: { user } });
    }
    if (path.endsWith("/logout")) {
      loggedIn = false;
      return route.fulfill({ status: 204 });
    }
    if (path.endsWith("/doctor-access"))
      return route.fulfill({
        status: loggedIn ? 200 : 401,
        json: loggedIn ? user : { detail: "Cần đăng nhập" },
      });
    return route.fulfill({ json: { user: loggedIn ? user : null } });
  });
  await page.goto("/dang-nhap");
  await page.getByLabel("Email", { exact: true }).fill(user.email);
  await page.getByLabel("Mật khẩu", { exact: true }).fill("ExampleOnly123!");
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page).toHaveURL(/\/khong-gian-bac-si$/);
  await expect(
    page.getByRole("heading", { name: "Không gian bác sĩ", exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Không gian bác sĩ", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  await expect(page).toHaveURL(/\/dang-nhap\?/);
  expect(loggedIn).toBe(false);
});

test("auth pages are responsive, accessible, and preserve login errors", async ({
  page,
}) => {
  await page.route("**/api/auth/**", (route) => {
    if (route.request().method() === "POST")
      return route.fulfill({
        status: 401,
        json: { detail: "Email hoặc mật khẩu không đúng." },
      });
    return route.fulfill({ json: { user: null } });
  });
  for (const path of ["/dang-nhap", "/dang-ky"]) {
    await page.goto(path);
    await page.getByRole("heading", { level: 1 }).waitFor();
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(
      result.violations.map((item) => ({
        id: item.id,
        nodes: item.nodes.map((node) => node.target),
      })),
    ).toEqual([]);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    await page.screenshot({
      path: `test-results/${path.includes("dang-ky") ? "register" : "login"}-${test.info().project.name}.png`,
      fullPage: true,
    });
  }
  await expect(page.getByRole("radio")).toHaveCount(0);
  await expect(page.getByLabel("Mã mời bác sĩ")).toHaveCount(0);
  await page.goto("/dang-nhap");
  await page.getByLabel("Email", { exact: true }).fill("test@example.com");
  await page.getByLabel("Mật khẩu", { exact: true }).fill("WrongPassword123!");
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText(
    "Email hoặc mật khẩu không đúng.",
  );
  await expect(page.getByLabel("Email", { exact: true })).toHaveValue(
    "test@example.com",
  );
  await expect(
    page.getByRole("button", { name: "Đăng nhập", exact: true }),
  ).toBeEnabled();
});

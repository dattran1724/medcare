import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const admin = {
  id: "admin-one",
  name: "Nguyễn Minh An",
  email: "admin@example.com",
  role: "ADMIN",
};
const doctor = {
  id: "doctor-one",
  name: "Bác sĩ Thanh",
  email: "doctor@example.com",
  role: "DOCTOR",
};
const patient = {
  id: "patient-one",
  name: "Lê Thanh An",
  email: "patient@example.com",
  role: "PATIENT",
};
type User = typeof admin;

async function mockAccounts(page: Page, initial: User | null = admin) {
  const state = {
    user: initial,
    users: [admin, doctor, patient],
    listCalls: 0,
    failList: false,
  };
  await page.route("**/api/auth/**", (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const path = url.pathname;
    if (path.endsWith("/login")) {
      expect(request.postDataJSON()).not.toHaveProperty("role");
      state.user = admin;
      return route.fulfill({ json: { user: admin } });
    }
    if (path.endsWith("/logout")) {
      state.user = null;
      return route.fulfill({ status: 204 });
    }
    if (path.endsWith("/admin-access"))
      return route.fulfill({
        status: state.user?.role === "ADMIN" ? 200 : 403,
        json: state.user || { detail: "Không có quyền" },
      });
    if (path.endsWith("/accounts")) {
      state.listCalls++;
      if (state.user?.role !== "ADMIN")
        return route.fulfill({
          status: 403,
          json: { detail: "Không có quyền" },
        });
      if (request.method() === "POST") {
        const body = request.postDataJSON();
        expect(body.role).toBe("DOCTOR");
        expect(body).not.toHaveProperty("doctor_invite");
        const item = {
          id: "doctor-new",
          name: body.name,
          email: body.email,
          role: body.role,
        };
        state.users.push(item);
        return route.fulfill({ status: 201, json: item });
      }
      if (state.failList)
        return route.fulfill({
          status: 503,
          json: { detail: "Chưa tải được tài khoản. Thử lại." },
        });
      const role = url.searchParams.get("role");
      const items = state.users.filter((user) => !role || user.role === role);
      const offset = Number(url.searchParams.get("offset"));
      const limit = Number(url.searchParams.get("limit"));
      return route.fulfill({
        json: {
          items: items.slice(offset, offset + limit),
          total: items.length,
          counts: Object.fromEntries(
            ["PATIENT", "DOCTOR", "ADMIN"].map((value) => [
              value,
              state.users.filter((user) => user.role === value).length,
            ]),
          ),
        },
      });
    }
    return route.fulfill({ json: { user: state.user } });
  });
  return state;
}

test("administrator publishes catalog and confirms a booked visit", async ({
  page,
}) => {
  await mockAccounts(page);
  let catalog = { revision: 0, specialties: [], doctors: [], articles: [] };
  await page.route("**/api/admin/clinic", (route) => {
    if (route.request().method() === "PUT") {
      const body = route.request().postDataJSON();
      expect(body.revision).toBe(catalog.revision);
      expect(body.specialties[0].id).toBe("noi-tong-quat");
      expect(body.specialties[0].details).toEqual({
        audience: "Người trưởng thành",
        visit_topics: ["Khám ban đầu", "Theo dõi định kỳ"],
        source_url: null,
        preparation: { items: ["Mang đơn thuốc"], source_url: null },
      });
      catalog = { ...body, revision: body.revision + 1 };
    }
    return route.fulfill({ json: catalog });
  });
  const booking = {
    id: "admin-appt",
    name: "Bệnh nhân thử nghiệm",
    phone: "0901234567",
    date: "2099-04-03",
    time: "08:00",
    reason: "",
    status: "PENDING",
    doctor_name: "Bác sĩ thử nghiệm",
    specialty_name: "Nội tổng quát",
  };
  await page.route("**/api/appointments**", (route) => {
    if (route.request().method() === "POST") {
      expect(new URL(route.request().url()).pathname).toBe(
        "/api/appointments/admin-appt/confirm",
      );
      booking.status = "CONFIRMED";
      return route.fulfill({ json: booking });
    }
    return route.fulfill({ json: { items: [booking], total: 1 } });
  });
  await page.goto("/quan-tri/danh-muc");
  await page.getByLabel("Mã URL").fill("noi-tong-quat");
  await page.getByLabel("Tên chuyên khoa").fill("Nội tổng quát");
  await page.getByLabel("Mô tả").fill("Nội dung thử nghiệm.");
  await page.getByLabel("Đối tượng tiếp nhận").fill("Người trưởng thành");
  await page
    .getByLabel("Nội dung khám (mỗi mục một dòng)")
    .fill("Khám ban đầu\nTheo dõi định kỳ");
  await page
    .getByLabel("Chuẩn bị trước buổi khám (mỗi mục một dòng)")
    .fill("Mang đơn thuốc");
  await page.getByRole("button", { name: "Lưu và công bố" }).click();
  await expect(page.getByRole("status")).toHaveText(
    "Đã cập nhật nội dung công khai.",
  );
  await page.getByRole("link", { name: "Lịch hẹn", exact: true }).click();
  await page.getByRole("button", { name: "Xác nhận", exact: true }).click();
  await expect(page.locator(".appointment-card .badge")).toHaveText(
    "Đã xác nhận",
  );
});

test("shared login opens admin workspace and provisions a doctor", async ({
  page,
}) => {
  const state = await mockAccounts(page, null);
  await page.goto("/dang-nhap");
  await expect(page.getByRole("radio")).toHaveCount(0);
  await page.getByLabel("Email", { exact: true }).fill(admin.email);
  await page.getByLabel("Mật khẩu", { exact: true }).fill("ExampleOnly123!");
  await page.getByRole("button", { name: "Đăng nhập", exact: true }).click();
  await expect(page).toHaveURL(/\/quan-tri$/);
  await expect(
    page.getByRole("heading", { name: "Tổng quan phòng khám" }),
  ).toBeVisible();
  await expect(page.locator(".site-header")).toHaveCount(0);
  await page
    .getByRole("navigation", { name: "Điều hướng quản trị" })
    .getByRole("link", { name: "Tài khoản", exact: true })
    .click();
  await expect(page.getByText("3 tài khoản", { exact: true })).toBeVisible();
  await page.getByLabel("Lọc vai trò").selectOption("DOCTOR");
  await expect(page.getByText("1 tài khoản", { exact: true })).toBeVisible();
  await expect(page.getByRole("cell", { name: doctor.email })).toBeVisible();
  await expect(page.getByRole("cell", { name: patient.email })).toHaveCount(0);
  await page
    .getByRole("button", { name: "Tạo tài khoản", exact: true })
    .click();
  await page.getByLabel("Họ và tên", { exact: true }).fill("Bác sĩ Hương");
  await page.getByLabel("Email", { exact: true }).fill("huong@example.com");
  await page.getByLabel("Mật khẩu ban đầu").fill("ExampleOnly123!");
  await expect(page.locator('select[name="role"] option')).toHaveCount(2);
  await page.getByRole("button", { name: "Lưu tài khoản" }).click();
  await expect(page.locator(".admin-notice")).toContainText(
    "Đã tạo tài khoản bác sĩ cho Bác sĩ Hương",
  );
  await expect(
    page.getByRole("cell", { name: "huong@example.com" }),
  ).toBeVisible();
  await expect(page.getByText("4 tài khoản", { exact: true })).toBeVisible();
  expect(state.user?.role).toBe("ADMIN");
  expect(
    await page.evaluate(() => JSON.stringify(sessionStorage)),
  ).not.toContain("ExampleOnly123!");
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Tài khoản & quyền truy cập" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Đăng xuất", exact: true }).click();
  await expect(page).toHaveURL(/\/dang-nhap\?/);
  expect(state.user).toBeNull();
});

test("guest, patient and doctor cannot open admin data", async ({ page }) => {
  const state = await mockAccounts(page, null);
  await page.goto("/quan-tri/tai-khoan");
  await expect(page).toHaveURL(/\/dang-nhap\?next=/);
  expect(state.listCalls).toBe(0);
  for (const user of [patient, doctor]) {
    state.user = user;
    await page.goto("/quan-tri?role=ADMIN");
    await expect(
      page.getByRole("heading", { name: "Trang dành cho quản trị viên" }),
    ).toBeVisible();
    await expect(page.locator(".admin-shell")).toHaveCount(0);
  }
  expect(state.listCalls).toBe(0);
});

test("admin list paginates and recovers from API errors", async ({ page }) => {
  const state = await mockAccounts(page);
  for (let index = 0; index < 22; index++)
    state.users.push({
      ...patient,
      id: `patient-${index + 2}`,
      email: `user${index}@example.com`,
    });
  state.failList = true;
  await page.goto("/quan-tri/tai-khoan");
  await expect(page.getByRole("alert")).toContainText(
    "Chưa tải được tài khoản",
  );
  state.failList = false;
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.getByText("25 tài khoản", { exact: true })).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(20);
  await page.getByRole("button", { name: "Trang sau" }).click();
  await expect(page.locator("tbody tr")).toHaveCount(5);
  await page.getByLabel("Lọc vai trò").selectOption("ADMIN");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await expect(page.getByRole("cell", { name: admin.email })).toBeVisible();
});

test("admin pages work on desktop and mobile with accessible forms", async ({
  page,
}) => {
  await mockAccounts(page);
  for (const path of [
    "/quan-tri",
    "/quan-tri/tai-khoan",
    "/quan-tri/lich-hen",
  ]) {
    await page.goto(path);
    await page.getByRole("heading", { level: 1 }).waitFor();
    if (path.endsWith("tai-khoan"))
      await page
        .getByRole("button", { name: "Tạo tài khoản", exact: true })
        .click();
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
      path: `test-results/admin-${path.split("/").at(-1)}-${test.info().project.name}.png`,
      fullPage: true,
    });
  }
});

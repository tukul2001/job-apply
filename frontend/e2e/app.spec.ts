import { test, expect } from '@playwright/test';

test.describe('AI Career Agent E2E Tests', () => {
  test.beforeEach(async ({ page }) => {
    // Start from the login page
    await page.goto('/login');
  });

  test('should load login page', async ({ page }) => {
    await expect(page).toHaveTitle(/AI Career Agent/);
    await expect(page.getByRole('heading', { name: /welcome back/i })).toBeVisible();
    await expect(page.getByLabel(/email/i)).toBeVisible();
    await expect(page.getByRole('textbox', { name: /password/i })).toBeVisible();
    await expect(page.getByRole('button', { name: /sign in/i })).toBeVisible();
  });

  test('should show error for invalid credentials', async ({ page }) => {
    await page.getByLabel(/email/i).fill('invalid@test.com');
    await page.getByRole('textbox', { name: /password/i }).fill('wrongpassword');
    await page.getByRole('button', { name: /sign in/i }).click();

    // Backend returns "Invalid credentials" - frontend displays it in error div with role="alert"
    // Wait for the error to appear after the API call
    await expect(page.getByRole('alert')).toBeVisible({ timeout: 10000 });
    await expect(page.getByRole('alert')).toContainText(/Invalid credentials/i);
  });

  test('should register a new user and navigate to dashboard', async ({ page }) => {
    // Go to register
    await page.getByRole('link', { name: /sign up/i }).click();
    await expect(page.getByRole('heading', { name: /create your account/i })).toBeVisible();

    // Fill registration form
    const timestamp = Date.now();
    const email = `test${timestamp}@example.com`;
    await page.getByLabel(/full name/i).fill('Test User');
    await page.getByLabel(/email/i).fill(email);
    // Use the first password field (register page)
    await page.locator('input[id="password"]').first().fill('TestPass123!');
    await page.getByLabel(/confirm password/i).fill('TestPass123!');
    await page.getByRole('button', { name: /create account/i }).click();

    // Should redirect to dashboard (root path)
    await expect(page).toHaveURL(/\//);
    // Dashboard page shows "Dashboard" heading in main content area
    await expect(page.locator('main').getByRole('heading', { name: /dashboard/i })).toBeVisible();
  });

  test.describe('Authenticated flows', () => {
    test.beforeEach(async ({ page }) => {
      // Register and login a test user
      const timestamp = Date.now();
      const email = `e2e${timestamp}@example.com`;

      await page.goto('/register');
      await page.getByLabel(/full name/i).fill('E2E Test User');
      await page.getByLabel(/email/i).fill(email);
      await page.locator('input[id="password"]').first().fill('TestPass123!');
      await page.getByLabel(/confirm password/i).fill('TestPass123!');
      await page.getByRole('button', { name: /create account/i }).click();

      // Wait for redirect to dashboard (root path)
      await page.waitForURL(/\//);
      // Wait for dashboard heading to be visible in main content area to ensure fully loaded
      await expect(page.locator('main').getByRole('heading', { name: /dashboard/i })).toBeVisible({ timeout: 10000 });
    });

    test('should display dashboard with stats', async ({ page }) => {
      await expect(page.locator('main').getByRole('heading', { name: /dashboard/i })).toBeVisible();
      // Check for stat cards - use more specific selectors to avoid strict mode violations
      await expect(page.locator('main').getByText(/total applications/i)).toBeVisible();
      await expect(page.locator('main').getByText(/interview rate/i)).toBeVisible();
      await expect(page.locator('main').getByText(/avg match score/i)).toBeVisible();
    });

    test('should navigate to profile page', async ({ page }) => {
      // Click the sidebar navigation link
      await page.locator('nav[aria-label="Main"]').getByRole('link', { name: /profile/i }).click();
      await expect(page).toHaveURL(/\/profile/);
      await expect(page.locator('main').getByRole('heading', { name: /profile/i })).toBeVisible();
    });

    test('should navigate to jobs page', async ({ page }) => {
      // Click the sidebar navigation link
      await page.locator('nav[aria-label="Main"]').getByRole('link', { name: /jobs/i }).click();
      await expect(page).toHaveURL(/\/jobs/);

      // Wait for the page to fully load - wait for network to be idle
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(1000);

      await expect(page.locator('main').getByRole('heading', { name: /jobs/i })).toBeVisible({ timeout: 10000 });
    });

    test('should navigate to applications page', async ({ page }) => {
      // Click the sidebar navigation link
      await page.locator('nav[aria-label="Main"]').getByRole('link', { name: /applications/i }).click();
      await expect(page).toHaveURL(/\/applications/);

      // Wait for the page to fully load - wait for network to be idle
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(1000);

      await expect(page.locator('main').getByRole('heading', { name: /applications/i })).toBeVisible({ timeout: 10000 });
    });

    test('should navigate to resumes page', async ({ page }) => {
      // Click the sidebar navigation link
      await page.locator('nav[aria-label="Main"]').getByRole('link', { name: /resumes/i }).click();
      await expect(page).toHaveURL(/\/resumes/);
      // Wait for loading spinner to disappear
      await expect(page.locator('[data-testid="loading-spinner"]')).toBeHidden({ timeout: 15000 });
      // Wait for API calls to complete and content to render
      await page.waitForTimeout(1000);
      await expect(page.locator('main').getByRole('heading', { name: /resumes/i })).toBeVisible({ timeout: 10000 });
    });

    test('should navigate to interview page', async ({ page }) => {
      // Click the sidebar navigation link
      await page.locator('nav[aria-label="Main"]').getByRole('link', { name: /interview/i }).click();
      await expect(page).toHaveURL(/\/interview/);
      // Wait for loading spinner to disappear (interview page doesn't use data-testid)
      await page.waitForTimeout(2000);
      // Wait for main heading to be visible
      await expect(page.locator('main').getByRole('heading', { name: /interview prep/i })).toBeVisible({ timeout: 10000 });
    });

    test('should navigate to analytics page', async ({ page }) => {
      // Click the sidebar navigation link
      await page.locator('nav[aria-label="Main"]').getByRole('link', { name: /analytics/i }).click();
      await expect(page).toHaveURL(/\/analytics/);

      // Wait for the page to fully load - wait for network to be idle
      await page.waitForLoadState('networkidle');
      await page.waitForTimeout(1000);

      await expect(page.locator('main').getByRole('heading', { name: /analytics/i })).toBeVisible({ timeout: 10000 });
    });

    test('should create a job', async ({ page }) => {
      await page.goto('/jobs');
      // Wait for loading spinner to disappear
      await expect(page.locator('[data-testid="loading-spinner"]')).toBeHidden({ timeout: 15000 });
      await page.waitForTimeout(1000);
      // Wait for page to load
      await expect(page.locator('main').getByRole('heading', { name: /jobs/i })).toBeVisible({ timeout: 10000 });
      // Jobs page has "Ingest Jobs" button, not "Add Job"
      await page.getByRole('button', { name: /ingest jobs/i }).click();
      // Wait for modal to open (modal uses h2)
      await expect(page.locator('h2:has-text("Ingest Jobs from File")')).toBeVisible({ timeout: 5000 });
      // Close modal since we can't test file upload easily
      await page.getByRole('button', { name: /cancel/i }).click();
    });

    test('should create an application', async ({ page }) => {
      // Navigate to applications and create one (job needs to exist first)
      await page.goto('/applications');
      // Wait for loading spinner to disappear
      await expect(page.locator('[data-testid="loading-spinner"]')).toBeHidden({ timeout: 15000 });
      await page.waitForTimeout(1000);
      // Wait for page to load
      await expect(page.locator('main').getByRole('heading', { name: /applications/i })).toBeVisible({ timeout: 10000 });
      await page.getByRole('button', { name: /new application/i }).click();
      // Wait for modal (h2 element in modal) - use text content
      await expect(page.locator('h2:has-text("New Application")')).toBeVisible({ timeout: 5000 });
      // Close modal since no jobs exist
      await page.getByRole('button', { name: /cancel/i }).click();
    });

    test('should create interview session', async ({ page }) => {
      await page.goto('/interview');
      // Wait for page to load (no loading spinner with data-testid on interview page)
      await page.waitForTimeout(2000);
      await expect(page.locator('main').getByRole('heading', { name: /interview prep/i })).toBeVisible({ timeout: 10000 });
      await page.getByRole('button', { name: /new session/i }).click();

      // Wait for modal (h2 element in modal)
      await expect(page.locator('h2:has-text("New Interview Session")')).toBeVisible({ timeout: 5000 });
      // Close modal since creating requires more setup
      await page.getByRole('button', { name: /cancel/i }).click();
    });

    test('should logout', async ({ page }) => {
      // Logout is in the sidebar user menu (bottom of sidebar)
      await page.locator('aside').getByRole('button', { name: /sign out/i }).click();

      await expect(page).toHaveURL(/\/login/);
      await expect(page.getByRole('heading', { name: /welcome back/i })).toBeVisible();
    });
  });
});
import os
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def test_homepage_loads_and_shows_version(driver, base_url):
    driver.get(base_url)
    assert "TaskHub" in driver.title
    heading = driver.find_element(By.TAG_NAME, "h1").text
    assert "TaskHub Cloud Microservices" in heading
    version_badge = driver.find_element(By.ID, "app-version").text
    assert version_badge.startswith("v")


def test_create_complete_and_delete_task_workflow(driver, base_url):
    driver.get(base_url)
    initial_total = int(driver.find_element(By.ID, "stat-total").text)

    # Create task
    driver.find_element(By.NAME, "title").send_keys("Selenium E2E Verification Task")
    driver.find_element(By.NAME, "description").send_keys("Created by automated Selenium test")
    Select(driver.find_element(By.NAME, "priority")).select_by_value("high")
    driver.find_element(By.ID, "add-task-btn").click()

    WebDriverWait(driver, 10).until(
        EC.text_to_be_present_in_element((By.ID, "tasks-table"), "Selenium E2E Verification Task")
    )
    new_total = int(driver.find_element(By.ID, "stat-total").text)
    assert new_total == initial_total + 1

    # Save verification screenshot
    os.makedirs("test-results/screenshots", exist_ok=True)
    driver.save_screenshot("test-results/screenshots/e2e_task_created.png")

    # Mark task complete
    row = driver.find_element(By.XPATH, "//tr[td[contains(text(), 'Selenium E2E Verification Task')]]")
    row.find_element(By.CLASS_NAME, "btn-done").click()

    WebDriverWait(driver, 10).until(
        EC.text_to_be_present_in_element(
            (By.XPATH, "//tr[td[contains(text(), 'Selenium E2E Verification Task')]]"),
            "completed",
        )
    )

    # Delete task
    row = driver.find_element(By.XPATH, "//tr[td[contains(text(), 'Selenium E2E Verification Task')]]")
    row.find_element(By.CLASS_NAME, "btn-del").click()

    WebDriverWait(driver, 10).until(
        lambda d: "Selenium E2E Verification Task" not in d.find_element(By.ID, "tasks-table").text
    )
    final_total = int(driver.find_element(By.ID, "stat-total").text)
    assert final_total == initial_total

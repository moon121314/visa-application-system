from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

options = Options()
options.add_experimental_option("detach", True)

driver = webdriver.Chrome(options=options)
wait = WebDriverWait(driver, 20)

try:
    # Open application page
    driver.get("http://127.0.0.1:8000/")

    wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))

    print("\n========== SELENIUM TEST RESULTS ==========")

    # 1. Check page title
    print("Page title:", driver.title)

    # 2. Check application form
    forms = driver.find_elements(By.TAG_NAME, "form")
    print("Forms found:", len(forms))

    # 3. Check input fields
    inputs = driver.find_elements(By.CSS_SELECTOR, "input:not([type='hidden'])")
    print("Input fields found:", len(inputs))

    # 4. Check textareas
    textareas = driver.find_elements(By.TAG_NAME, "textarea")
    print("Textareas found:", len(textareas))

    # 5. Check submit buttons
    buttons = driver.find_elements(
        By.CSS_SELECTOR, "button[type='submit'], input[type='submit']"
    )

    print("Submit buttons found:", len(buttons))

    for button in buttons:
        print(
            "Submit button:",
            button.text or button.get_attribute("value"),
            "| Enabled:",
            button.is_enabled(),
        )

    print("\n========== TEST COMPLETED ==========")

except (TimeoutException, WebDriverException) as error:
    print("TEST FAILED:", error)
    print("Make sure Django is running in another terminal with:")
    print("python manage.py runserver 127.0.0.1:8000")

finally:
    driver.quit()

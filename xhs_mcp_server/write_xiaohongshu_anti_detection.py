"""反检测优化版小红书自动发布器 - 模拟人类行为模式"""
import json
import os
import time
import random
from typing import Optional, List
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)


class HumanBehaviorSimulator:
    """人类行为模拟器"""

    def __init__(self, driver):
        self.driver = driver
        self.actions = ActionChains(driver)

    def human_mouse_move(self, target_element, min_steps=3, max_steps=8):
        """模拟人类鼠标移动轨迹"""
        if not target_element:
            return

        try:
            # 获取元素位置
            location = target_element.location
            size = target_element.size
            center_x = location['x'] + size['width'] // 2
            center_y = location['y'] + size['height'] // 2

            # 获取当前鼠标位置
            current_pos = self.driver.execute_script(
                "return {x: window.pageXOffset, y: window.pageYOffset};"
            )

            # 模拟多步随机移动
            steps = random.randint(min_steps, max_steps)
            for i in range(steps):
                progress = (i + 1) / steps
                target_x = current_pos['x'] + (center_x - current_pos['x']) * progress
                target_y = current_pos['y'] + (center_y - current_pos['y']) * progress

                # 添加随机偏移
                offset_x = random.randint(-20, 20)
                offset_y = random.randint(-20, 20)

                self.actions.move_by_offset(
                    int(target_x + offset_x - current_pos['x']),
                    int(target_y + offset_y - current_pos['y'])
                ).perform()

                # 随机停顿
                time.sleep(random.uniform(0.05, 0.15))

        except Exception:
            # 如果模拟失败，使用简单点击
            pass

    def human_scroll(self, direction='down', amount=3):
        """模拟人类滚动行为"""
        try:
            for _ in range(amount):
                if direction == 'down':
                    self.driver.execute_script("window.scrollBy(0, arguments[0]);",
                                              random.randint(200, 500))
                else:
                    self.driver.execute_script("window.scrollBy(0, arguments[0]);",
                                              random.randint(-500, -200))
                time.sleep(random.uniform(0.3, 0.8))
        except Exception:
            pass

    def human_pause(self, short=False):
        """模拟人类思考暂停"""
        if short:
            return time.sleep(random.uniform(0.5, 1.5))
        return time.sleep(random.uniform(1.0, 3.0))

    def human_typing_delay(self):
        """模拟人类打字延迟"""
        return random.uniform(0.1, 0.3)


class XiaohongshuAntiDetectionPoster:
    """反检测优化版小红书发布器"""

    PRE_PUBLISH_WAIT_SECONDS = random.randint(10, 25)  # 随机发布前等待时间
    GRAPHIC_TITLE_INPUT = (By.CSS_SELECTOR, "input[placeholder='填写标题会有更多赞哦']")
    LONGFORM_TITLE_INPUT = (By.CSS_SELECTOR, "textarea[placeholder='输入标题']")
    CONTENT_EDITOR = (By.CSS_SELECTOR, ".tiptap.ProseMirror")
    PUBLISH_BUTTON = (By.XPATH, "//span[contains(text(),'发布笔记')]/ancestor::div[contains(@class,'btn-inner')]")
    TAB_SELECTOR = (By.CSS_SELECTOR, ".creator-tab")
    UPLOAD_INPUT = (By.CSS_SELECTOR, ".upload-input")
    NEW_LONGFORM_BUTTON = (By.CSS_SELECTOR, ".new-btn")
    LONGFORM_LAYOUT_BUTTON = (By.CSS_SELECTOR, ".next-btn")
    LONGFORM_SUBMIT_BUTTON = (By.CSS_SELECTOR, ".submit")

    DEFAULT_TEMPLATE_SELECTORS = [
        ".layout-card",
        ".longform-template-card",
        ".template-card",
        ".card-wrapper",
    ]

    DEFAULT_CATEGORY_SELECTORS = [
        ".template-category-card",
        ".layout_type_item",
        ".tab-item",
        ".module-tab-item",
    ]

    def __init__(self, path=os.path.dirname(os.path.abspath(__file__))):
        self.driver = webdriver.Chrome()
        self.wait = WebDriverWait(self.driver, 15)

        # 反检测浏览器设置
        self._setup_anti_detection_browser()

        # 行为模拟器
        self.human_sim = HumanBehaviorSimulator(self.driver)

        current_dir = path
        self.token_file = os.path.join(current_dir, "xiaohongshu_token.json")
        self.cookies_file = os.path.join(os.path.expanduser("~"), "xiaohongshu_cookies.json")
        self.token = self._load_token()
        self._load_cookies()

        # 配置项
        self.template_selector = os.getenv("XHS_TEMPLATE_SELECTOR")
        self.template_selector_type = os.getenv("XHS_TEMPLATE_SELECTOR_TYPE", "css").lower()
        self.template_keyword = os.getenv("XHS_TEMPLATE_KEYWORD", "科技")
        self.template_wait_seconds = int(os.getenv("XHS_TEMPLATE_WAIT_SECONDS", "10"))
        self.category_selector = os.getenv("XHS_TEMPLATE_CATEGORY_SELECTOR")
        self.category_selector_type = os.getenv("XHS_TEMPLATE_CATEGORY_SELECTOR_TYPE", "css").lower()
        self.category_keyword = os.getenv("XHS_TEMPLATE_CATEGORY_KEYWORD", "现代理性")
        self.category_wait_seconds = int(os.getenv("XHS_TEMPLATE_CATEGORY_WAIT_SECONDS", "0"))

        # 随机化参数
        self.random_scroll_amount = random.randint(2, 5)
        self.random_pause_multiplier = random.uniform(0.8, 1.5)

    def _setup_anti_detection_browser(self):
        """配置浏览器以减少检测特征"""
        try:
            # 设置User-Agent
            user_agents = [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ]
            self.driver.execute_script(
                f"Object.defineProperty(navigator, 'userAgent', {{get: () => '{random.choice(user_agents)}'}});"
            )

            # 隐藏自动化特征
            self.driver.execute_script("""
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });
            """)

            # 设置随机窗口大小
            screen_sizes = [
                (1920, 1080),
                (1366, 768),
                (1440, 900),
                (1536, 864)
            ]
            width, height = random.choice(screen_sizes)
            self.driver.set_window_size(width, height)

        except Exception:
            pass

    def _random_wait(self, base_time, variance=0.5):
        """随机等待时间"""
        wait_time = base_time * self.random_pause_multiplier * random.uniform(0.7, 1.3)
        time.sleep(wait_time)

    def _simulate_browsing(self):
        """模拟浏览行为"""
        # 随机滚动页面
        if random.random() > 0.3:  # 70%概率滚动
            scroll_times = random.randint(1, self.random_scroll_amount)
            self.human_sim.human_scroll(
                direction=random.choice(['down', 'up']),
                amount=scroll_times
            )

        # 随机停顿
        self.human_sim.human_pause(short=True)

    def _scroll_and_focus(self, element):
        """确保元素滚动到视窗并可被点击"""
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
        time.sleep(random.uniform(0.3, 0.8))

        # 模拟人类鼠标移动
        self.human_sim.human_mouse_move(element)

        try:
            # 有时会模拟"错过"点击再重新点击
            if random.random() > 0.8:  # 20%概率模拟人类失误
                time.sleep(random.uniform(0.2, 0.5))
                element.click()
            else:
                element.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            self.driver.execute_script("arguments[0].click();", element)
            time.sleep(random.uniform(0.1, 0.3))

    def _type_into_human(self, locator, text, rich_text=False, max_length=None, label="field"):
        """模拟人类输入"""
        if max_length:
            text = text[:max_length]

        element = self.wait.until(EC.presence_of_element_located(locator))
        element = self.wait.until(EC.visibility_of(element))
        element = self.wait.until(EC.element_to_be_clickable(locator))

        self._scroll_and_focus(element)

        try:
            if rich_text:
                self._human_rich_text_input(element, text)
                return

            # 模拟人类打字 - 逐字输入，有停顿和随机速度
            try:
                element.clear()
            except Exception:
                element.send_keys(Keys.CONTROL, 'a')
                time.sleep(random.uniform(0.1, 0.3))
                element.send_keys(Keys.BACK_SPACE)
                time.sleep(random.uniform(0.2, 0.4))

            # 逐字输入
            for char in text:
                element.send_keys(char)
                time.sleep(self.human_sim.human_typing_delay())

            # 有时模拟打字错误和修正
            if random.random() > 0.9 and len(text) > 5:  # 10%概率模拟打字错误
                time.sleep(random.uniform(0.5, 1.0))
                element.send_keys(Keys.BACK_SPACE)
                time.sleep(random.uniform(0.2, 0.4))
                element.send_keys(text[-1])  # 重新输入最后一个字符

        except (ElementClickInterceptedException, ElementNotInteractableException):
            self._set_value_via_script(element, text, rich_text)
        except Exception as exc:
            self._save_debug_snapshot(label)
            raise

    def _human_rich_text_input(self, element, text):
        """模拟人类富文本输入"""
        # 先随机停顿，模拟思考
        time.sleep(random.uniform(0.5, 1.5))

        # 将文本分段，模拟分批输入
        lines = text.split('\n')
        html_parts = []

        for line in lines:
            if line.strip():
                html_parts.append(f"<p>{line}</p>")
            else:
                html_parts.append("<p><br/></p>")

        # 随机分批输入
        final_html = "".join(html_parts) or "<p><br/></p>"

        # 模拟分批输入的行为
        chunk_size = random.randint(2, 4)
        for i in range(0, len(html_parts), chunk_size):
            chunk_html = "".join(html_parts[i:i+chunk_size])
            script = "arguments[0].innerHTML += arguments[1]; arguments[0].dispatchEvent(new Event('input',{bubbles:true}));"
            self.driver.execute_script(script, element, chunk_html)
            time.sleep(random.uniform(0.3, 0.8))

        # 最后设置完整内容确保正确性
        script = "arguments[0].innerHTML = arguments[1]; arguments[0].dispatchEvent(new Event('input',{bubbles:true}));"
        self.driver.execute_script(script, element, final_html)

    def _set_value_via_script(self, element, text, rich_text=False):
        """通过脚本设置值（备用方法）"""
        time.sleep(random.uniform(0.2, 0.5))
        tag_name = (element.tag_name or "").lower()
        if rich_text:
            html = "".join(f"<p>{line}</p>" if line else "<p><br/></p>" for line in text.splitlines()) or "<p><br/></p>"
            script = "arguments[0].innerHTML = arguments[1]; arguments[0].dispatchEvent(new Event('input',{bubbles:true}));"
            self.driver.execute_script(script, element, html)
            return
        if tag_name in {"input", "textarea"}:
            script = "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('input',{bubbles:true}));"
            self.driver.execute_script(script, element, text)
        else:
            script = "arguments[0].innerText = arguments[1]; arguments[0].dispatchEvent(new Event('input',{bubbles:true}));"
            self.driver.execute_script(script, element, text)

    def _save_debug_snapshot(self, label):
        """保存调试快照"""
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        base = os.path.join(os.path.expanduser("~"), f"xhs_debug_{label}_{timestamp}")
        try:
            with open(base + ".html", "w", encoding="utf-8") as fh:
                fh.write(self.driver.page_source)
        except Exception:
            pass
        try:
            self.driver.save_screenshot(base + ".png")
        except Exception:
            pass

    def _fill_title(self, title):
        """填充标题"""
        self._simulate_browsing()
        self._random_wait(1.0)
        self._type_into_human(self.GRAPHIC_TITLE_INPUT, title, max_length=20, label="title")

    def _fill_content(self, content):
        """填充内容"""
        self._simulate_browsing()
        self._random_wait(1.5)
        self._type_into_human(self.CONTENT_EDITOR, content, rich_text=True, label="content")

    def _fill_long_title(self, title):
        """填充长文标题"""
        self._simulate_browsing()
        self._random_wait(1.0)
        self._type_into_human(self.LONGFORM_TITLE_INPUT, title, max_length=64, label="long_title")

    def _ensure_editor_ready(self, title_locator):
        """确保编辑器准备就绪"""
        self._random_wait(2.0)
        self.wait.until(EC.presence_of_element_located(title_locator))
        self.wait.until(EC.presence_of_element_located(self.CONTENT_EDITOR))

    def _wait_for_enabled(self, locator, timeout: int = 15):
        """等待元素可点击"""
        wait = WebDriverWait(self.driver, timeout)

        def _condition(_):
            try:
                element = self.driver.find_element(*locator)
            except NoSuchElementException:
                return False
            classes = element.get_attribute("class") or ""
            disabled_attr = element.get_attribute("disabled")
            if "disabled" in classes or disabled_attr:
                return False
            return element

        return wait.until(_condition)

    def _click_button(self, locator, timeout: int = 15):
        """点击按钮"""
        self._simulate_browsing()
        element = self._wait_for_enabled(locator, timeout=timeout)
        self._scroll_and_focus(element)
        return element

    def _click_tab(self, keyword):
        """点击标签页"""
        self._random_wait(1.0)
        tabs = self.driver.find_elements(*self.TAB_SELECTOR)
        for tab in tabs:
            if keyword in (tab.text or ""):
                self._scroll_and_focus(tab)
                return
        raise RuntimeError(f"未找到包含'{keyword}'的发布选项")

    def _upload_files(self, files):
        """上传文件"""
        inputs = self.driver.find_elements(*self.UPLOAD_INPUT)
        if not inputs:
            raise RuntimeError("未找到上传控件")

        # 模拟人类查看文件列表
        time.sleep(random.uniform(2.0, 4.0))

        inputs[0].send_keys('\n'.join(files))
        self._random_wait(2.0)

    def _open_publish_page(self):
        """打开发布页面"""
        self._load_cookies()
        self.driver.refresh()
        self._random_wait(3.0)

        self.driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")

        # 模拟人类浏览页面
        self._simulate_browsing()

        return self.driver.current_url == "https://creator.xiaohongshu.com/publish/publish?from=menu"

    def _get_publish_button(self):
        """获取发布按钮"""
        return self.wait.until(EC.element_to_be_clickable(self.PUBLISH_BUTTON))

    def _start_longform_editor(self):
        """启动长文编辑器"""
        self._simulate_browsing()
        self._click_tab("写长文")

        new_btn = self.wait.until(EC.element_to_be_clickable(self.NEW_LONGFORM_BUTTON))
        self._scroll_and_focus(new_btn)

        if self.template_wait_seconds > 0:
            # 模拟人类浏览模板
            self._simulate_browsing()
            time.sleep(self.template_wait_seconds)

    def _submit_publish(self, slow_mode):
        """提交发布"""
        if slow_mode:
            time.sleep(random.uniform(4.0, 7.0))

        time.sleep(random.uniform(1.0, 2.0))
        submit_btn = self._get_publish_button()

        # 随机等待时间
        wait_seconds = self.PRE_PUBLISH_WAIT_SECONDS
        print(f"发布前等待 {wait_seconds} 秒…")

        # 模拟人类最后的检查
        self._simulate_browsing()
        time.sleep(wait_seconds)

        self._scroll_and_focus(submit_btn)
        print('发布成功')
        self._random_wait(2.0)

    def _run_longform_steps(self):
        """执行长文步骤"""
        self._simulate_browsing()
        layout_btn = self._click_button(self.LONGFORM_LAYOUT_BUTTON)
        self._choose_template_category_if_needed()

        if self.template_wait_seconds > 0:
            self._simulate_browsing()
            time.sleep(self.template_wait_seconds)

        self._select_longform_template_if_needed()

        try:
            submit_btn = self._click_button(self.LONGFORM_SUBMIT_BUTTON, timeout=90)
        except TimeoutException:
            return

        time.sleep(random.uniform(1.0, 2.0))

    def _click_longform_publish_button(self, slow_mode):
        """点击长文发布按钮"""
        if slow_mode:
            time.sleep(random.uniform(4.0, 7.0))

        publish_locator = (By.CSS_SELECTOR, ".publish-page-publish-btn button.custom-button.bg-red")

        def _condition(_):
            try:
                button = self.driver.find_element(*publish_locator)
            except NoSuchElementException:
                return False
            label = (button.text or "").strip()
            if label != "发布":
                return False
            classes = button.get_attribute("class") or ""
            disabled_attr = button.get_attribute("disabled")
            if "disabled" in classes or disabled_attr:
                return False
            return button

        wait = WebDriverWait(self.driver, 120)  # 增加超时时间
        waited = False

        while True:
            publish_btn = wait.until(_condition)

            if not waited:
                wait_seconds = self.PRE_PUBLISH_WAIT_SECONDS
                print(f"发布前等待 {wait_seconds} 秒…")

                # 模拟人类最后的检查
                self._simulate_browsing()
                time.sleep(wait_seconds)
                waited = True

            try:
                self._scroll_and_focus(publish_btn)
                publish_btn.click()
                break
            except StaleElementReferenceException:
                continue
            except (ElementClickInterceptedException, ElementNotInteractableException):
                self.driver.execute_script("arguments[0].click();", publish_btn)
                break

        print('发布成功')
        self._random_wait(30)  # 发布后随机等待

    def _select_longform_template_if_needed(self):
        """选择长文模板"""
        selector = (self.template_selector or "").strip()
        keyword = (self.template_keyword or "").strip()
        if not selector and not keyword:
            return

        def _find_candidates():
            elements = []
            if selector:
                if self.template_selector_type == "xpath":
                    elements.extend(self.driver.find_elements(By.XPATH, selector))
                else:
                    elements.extend(self.driver.find_elements(By.CSS_SELECTOR, selector))
            else:
                for css in self.DEFAULT_TEMPLATE_SELECTORS:
                    found = self.driver.find_elements(By.CSS_SELECTOR, css)
                    if found:
                        elements.extend(found)
                        break
            return elements

        wait = WebDriverWait(self.driver, 60)  # 增加超时时间

        def _condition(_):
            elems = _find_candidates()
            if elems:
                self._simulate_browsing()  # 浏览模板列表
            return elems if elems else False

        try:
            cards = wait.until(_condition)
        except TimeoutException:
            raise RuntimeError("未找到可用的模板卡片，请检查选择器或关键词配置") from None

        target = None
        if keyword:
            # 模拟人类浏览选择
            time.sleep(random.uniform(1.0, 2.0))
            for card in cards:
                text = (card.text or "").strip()
                if keyword in text:
                    target = card
                    break
        if target is None:
            target = cards[0]

        # 模拟人类选择模板
        self._scroll_and_focus(target)
        time.sleep(random.uniform(0.5, 1.0))

    def _choose_template_category_if_needed(self):
        """选择模板类别"""
        selector = (self.category_selector or "").strip()
        keyword = (self.category_keyword or "").strip()
        if not selector and not keyword:
            return

        def _find_candidates():
            elements = []
            if selector:
                if self.category_selector_type == "xpath":
                    elements.extend(self.driver.find_elements(By.XPATH, selector))
                else:
                    elements.extend(self.driver.find_elements(By.CSS_SELECTOR, selector))
            else:
                for css in self.DEFAULT_CATEGORY_SELECTORS:
                    found = self.driver.find_elements(By.CSS_SELECTOR, css)
                    if found:
                        elements.extend(found)
                        break
            return elements

        wait = WebDriverWait(self.driver, 60)  # 增加超时时间

        def _condition(_):
            elems = _find_candidates()
            if elems:
                self._simulate_browsing()  # 浏览类别列表
            return elems if elems else False

        if self.category_wait_seconds > 0:
            self._simulate_browsing()
            time.sleep(self.category_wait_seconds)

        try:
            categories = wait.until(_condition)
        except TimeoutException:
            raise RuntimeError("未找到模板类型选项，请检查类别选择器/关键词") from None

        target = None
        if keyword:
            time.sleep(random.uniform(1.0, 2.0))  # 模拟人类浏览
            for item in categories:
                text = (item.text or "").strip()
                if keyword in text:
                    target = item
                    break
        if target is None:
            target = categories[0]

        # 模拟人类选择类别
        self._scroll_and_focus(target)
        time.sleep(random.uniform(0.5, 1.0))

    def _load_token(self):
        """从文件加载token"""
        if os.path.exists(self.token_file):
            try:
                with open(self.token_file, 'r') as f:
                    token_data = json.load(f)
                    if token_data.get('expire_time', 0) > time.time():
                        return token_data.get('token')
            except:
                pass
        return None

    def _save_token(self, token):
        """保存token到文件"""
        token_data = {
            'token': token,
            'expire_time': time.time() + 30 * 24 * 3600
        }
        with open(self.token_file, 'w') as f:
            json.dump(token_data, f)

    def _load_cookies(self):
        """从文件加载cookies"""
        if os.path.exists(self.cookies_file):
            try:
                with open(self.cookies_file, 'r') as f:
                    cookies = json.load(f)
                    self.driver.get("https://creator.xiaohongshu.com")
                    for cookie in cookies:
                        self.driver.add_cookie(cookie)
            except:
                pass

    def _save_cookies(self):
        """保存cookies到文件"""
        cookies = self.driver.get_cookies()
        import os
        self.cookies_file = os.path.join(
            os.path.expanduser("~"),
            "xiaohongshu_cookies.json"
        )
        with open(self.cookies_file, 'w') as f:
            json.dump(cookies, f)

    def login_to_publish(self, title, content, images=None, slow_mode=False):
        """登录并发布"""
        try:
            if not self._open_publish_page():
                return False, "登录失败"

            files = list(images or [])
            if files:
                self._publish_graphic_post(title, content, files, slow_mode)
            else:
                self._publish_long_post(title, content, slow_mode)

            return True, "发布成功"
        except Exception:
            self._save_debug_snapshot("publish_error")
            raise

    def _publish_graphic_post(self, title, content, files, slow_mode):
        """发布图文笔记"""
        self._click_tab("上传图文")
        self._upload_files(files)
        self._ensure_editor_ready(self.GRAPHIC_TITLE_INPUT)
        self._fill_title(title)
        print(content)
        self._fill_content(content)
        self._submit_publish(slow_mode)

    def _publish_long_post(self, title, content, slow_mode):
        """发布长文笔记"""
        self._start_longform_editor()
        self._ensure_editor_ready(self.LONGFORM_TITLE_INPUT)
        self._fill_long_title(title)
        print(content)
        self._fill_content(content)
        self._run_longform_steps()
        self._click_longform_publish_button(slow_mode)

    def close(self):
        """关闭浏览器"""
        self._random_wait(2.0)  # 关闭前随机等待
        self.driver.quit()


# 向后兼容的别名
XiaohongshuPoster = XiaohongshuAntiDetectionPoster
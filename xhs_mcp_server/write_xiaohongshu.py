# 小红书的自动发稿
import json
import os
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)


class XiaohongshuPoster:
    PRE_PUBLISH_WAIT_SECONDS = 15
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

    def __init__(self,path=os.path.dirname(os.path.abspath(__file__))):
        #self.driver = webdriver.ChromiumEdge()#.Chrome()
        self.driver = webdriver.Chrome()
        self.wait = WebDriverWait(self.driver, 10)
        # 获取当前执行文件所在目录
        current_dir = path
        self.token_file = os.path.join(current_dir, "xiaohongshu_token.json")
        self.cookies_file = os.path.join(current_dir, "xiaohongshu_cookies.json")
        self.cookies_file = os.path.join(os.path.expanduser("~"),"xiaohongshu_cookies.json")
        self.token = self._load_token()
        self._load_cookies()
        self.template_selector = os.getenv("XHS_TEMPLATE_SELECTOR")
        self.template_selector_type = os.getenv("XHS_TEMPLATE_SELECTOR_TYPE", "css").lower()
        self.template_keyword = os.getenv("XHS_TEMPLATE_KEYWORD", "科技")
        self.template_wait_seconds = int(os.getenv("XHS_TEMPLATE_WAIT_SECONDS", "15"))
        self.category_selector = os.getenv("XHS_TEMPLATE_CATEGORY_SELECTOR")
        self.category_selector_type = os.getenv("XHS_TEMPLATE_CATEGORY_SELECTOR_TYPE", "css").lower()
        self.category_keyword = os.getenv("XHS_TEMPLATE_CATEGORY_KEYWORD", "现代理性")
        self.category_wait_seconds = int(os.getenv("XHS_TEMPLATE_CATEGORY_WAIT_SECONDS", "0"))

    def _scroll_and_focus(self, element):
        """确保元素滚动到视窗并可被点击"""
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
        time.sleep(0.2)
        try:
            element.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            self.driver.execute_script("arguments[0].click();", element)
            time.sleep(0.1)

    def _type_into(self, locator, text, rich_text=False, max_length=None, label="field"):
        """通用的输入方法，确保元素可交互后再输入"""
        if max_length:
            text = text[:max_length]
        element = self.wait.until(EC.presence_of_element_located(locator))
        element = self.wait.until(EC.visibility_of(element))
        element = self.wait.until(EC.element_to_be_clickable(locator))
        self._scroll_and_focus(element)
        try:
            if rich_text:
                self._set_value_via_script(element, text, rich_text=True)
                return
            try:
                element.clear()
            except Exception:
                element.send_keys(Keys.CONTROL, 'a')
                element.send_keys(Keys.BACK_SPACE)
            element.send_keys(text)
        except (ElementClickInterceptedException, ElementNotInteractableException):
            self._set_value_via_script(element, text, rich_text)
        except Exception as exc:
            self._save_debug_snapshot(label)
            raise

    def _set_value_via_script(self, element, text, rich_text=False):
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
        self._type_into(self.GRAPHIC_TITLE_INPUT, title, max_length=20, label="title")

    def _fill_content(self, content):
        self._type_into(self.CONTENT_EDITOR, content, rich_text=True, label="content")

    def _fill_long_title(self, title):
        self._type_into(self.LONGFORM_TITLE_INPUT, title, max_length=64, label="long_title")

    def _ensure_editor_ready(self, title_locator):
        self.wait.until(EC.presence_of_element_located(title_locator))
        self.wait.until(EC.presence_of_element_located(self.CONTENT_EDITOR))
    
    def _wait_for_enabled(self, locator, timeout: int = 10):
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

    def _click_button(self, locator, timeout: int = 10):
        element = self._wait_for_enabled(locator, timeout=timeout)
        self._scroll_and_focus(element)
        try:
            element.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            self.driver.execute_script("arguments[0].click();", element)
        return element

    def _click_tab(self, keyword):
        tabs = self.driver.find_elements(*self.TAB_SELECTOR)
        for tab in tabs:
            if keyword in (tab.text or ""):
                try:
                    tab.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", tab)
                time.sleep(1)
                return
        raise RuntimeError(f"未找到包含‘{keyword}’的发布选项")

    def _upload_files(self, files):
        inputs = self.driver.find_elements(*self.UPLOAD_INPUT)
        if not inputs:
            raise RuntimeError("未找到上传控件")
        inputs[0].send_keys('\n'.join(files))
        time.sleep(2)

    def _open_publish_page(self):
        self._load_cookies()
        self.driver.refresh()
        self.driver.get("https://creator.xiaohongshu.com/publish/publish?from=menu")
        time.sleep(3)
        return self.driver.current_url == "https://creator.xiaohongshu.com/publish/publish?from=menu"

    def _get_publish_button(self):
        return self.wait.until(EC.element_to_be_clickable(self.PUBLISH_BUTTON))

    def _start_longform_editor(self):
        self._click_tab("写长文")
        new_btn = self.wait.until(EC.element_to_be_clickable(self.NEW_LONGFORM_BUTTON))
        try:
            new_btn.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            self.driver.execute_script("arguments[0].click();", new_btn)
        if self.template_wait_seconds > 0:
            time.sleep(self.template_wait_seconds)

    def _submit_publish(self, slow_mode):
        if slow_mode:
            time.sleep(5)
        time.sleep(1)
        submit_btn = self._get_publish_button()
        wait_seconds = self.PRE_PUBLISH_WAIT_SECONDS
        print(f"发布前等待 {wait_seconds} 秒…")
        time.sleep(wait_seconds)
        try:
            submit_btn.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            self.driver.execute_script("arguments[0].click();", submit_btn)
        print('发布成功')
        time.sleep(2)

    def _run_longform_steps(self):
        self._click_button(self.LONGFORM_LAYOUT_BUTTON)
        self._choose_template_category_if_needed()
        if self.template_wait_seconds > 0:
            time.sleep(self.template_wait_seconds)
        self._select_longform_template_if_needed()
        try:
            self._click_button(self.LONGFORM_SUBMIT_BUTTON, timeout=60)
        except TimeoutException:
            return
        time.sleep(1)

    def _click_longform_publish_button(self, slow_mode):
        if slow_mode:
            time.sleep(5)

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

        wait = WebDriverWait(self.driver, 90)
        waited = False
        while True:
            publish_btn = wait.until(_condition)
            if not waited:
                wait_seconds = self.PRE_PUBLISH_WAIT_SECONDS
                print(f"发布前等待 {wait_seconds} 秒…")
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
        time.sleep(30)

    def _select_longform_template_if_needed(self):
        selector = (self.template_selector or "").strip()
        keyword = (self.template_keyword or "").strip()
        if not selector and not keyword:
            # 用户未指定时尝试跳过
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

        wait = WebDriverWait(self.driver, 30)

        def _condition(_):
            elems = _find_candidates()
            return elems if elems else False

        try:
            cards = wait.until(_condition)
        except TimeoutException:
            raise RuntimeError("未找到可用的模板卡片，请检查选择器或关键词配置") from None

        target = None
        if keyword:
            for card in cards:
                text = (card.text or "").strip()
                if keyword in text:
                    target = card
                    break
        if target is None:
            target = cards[0]

        try:
            self._scroll_and_focus(target)
            target.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            self.driver.execute_script("arguments[0].click();", target)
        time.sleep(1)

    def _choose_template_category_if_needed(self):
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

        wait = WebDriverWait(self.driver, 30)

        def _condition(_):
            elems = _find_candidates()
            return elems if elems else False

        if self.category_wait_seconds > 0:
            time.sleep(self.category_wait_seconds)

        try:
            categories = wait.until(_condition)
        except TimeoutException:
            raise RuntimeError("未找到模板类型选项，请检查类别选择器/关键词") from None

        target = None
        if keyword:
            for item in categories:
                text = (item.text or "").strip()
                if keyword in text:
                    target = item
                    break
        if target is None:
            target = categories[0]

        try:
            self._scroll_and_focus(target)
            target.click()
        except (ElementClickInterceptedException, ElementNotInteractableException):
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", target)
            self.driver.execute_script("arguments[0].click();", target)
        time.sleep(1)

    def _load_token(self):
        """从文件加载token"""
        if os.path.exists(self.token_file):
            try:
                with open(self.token_file, 'r') as f:
                    token_data = json.load(f)
                    # 检查token是否过期
                    if token_data.get('expire_time', 0) > time.time():
                        return token_data.get('token')
            except:
                pass
        return None

    def _save_token(self, token):
        """保存token到文件"""
        token_data = {
            'token': token,
            # token有效期设为30天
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
    def login_to_publish(self,title, content, images=None,slow_mode=False):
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
        self._click_tab("上传图文")
        self._upload_files(files)
        self._ensure_editor_ready(self.GRAPHIC_TITLE_INPUT)
        self._fill_title(title)
        print(content)
        self._fill_content(content)
        self._submit_publish(slow_mode)

    def _publish_long_post(self, title, content, slow_mode):
        self._start_longform_editor()
        self._ensure_editor_ready(self.LONGFORM_TITLE_INPUT)
        self._fill_long_title(title)
        print(content)
        self._fill_content(content)
        self._run_longform_steps()
        self._click_longform_publish_button(slow_mode)

    def login_to_publish_video(self,title, content, videos=None,slow_mode=False):
        try:
            if not self._open_publish_page():
                return False, "登录失败"
            self._click_tab("上传视频")
            if not videos:
                raise ValueError("请提供至少一个视频文件")
            self._upload_files(videos)
            self._ensure_editor_ready(self.GRAPHIC_TITLE_INPUT)
            self._fill_title(title)

            print(content)
            self._fill_content(content)
            self._submit_publish(slow_mode)
            return True, "发布成功"
        except Exception:
            self._save_debug_snapshot("publish_video_error")
            raise
    def login(self, phone, country_code="+86"):
        """登录小红书"""
        # 如果token有效则直接返回
        if self.token:
            return

        # 尝试加载cookies进行登录
        self.driver.get("https://creator.xiaohongshu.com/login")
        self._load_cookies()
        self.driver.refresh()
        time.sleep(3)
        # 检查是否已经登录
        if self.driver.current_url != "https://creator.xiaohongshu.com/login":
            print("使用cookies登录成功")
            self.token = self._load_token()
            self._save_cookies()
            time.sleep(2)
            return
        else:
            # 清理无效的cookies
            self.driver.delete_all_cookies()
            print("无效的cookies，已清理")

        # 如果cookies登录失败，则进行手动登录
        self.driver.get("https://creator.xiaohongshu.com/login")

        # 等待登录页面加载完成
        time.sleep(5)
        # 点击国家区号输入框
        skip = True
        if not skip:
            country_input = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='请选择选项']")))
            country_input.click()
            time.sleep(30)

            # 等待区号列表出现并点击+886
            # 等待区号列表出现并点击+86

            try:
                self.driver.find_element(By.XPATH,
                                         "/html/body/div[1]/div/div/div/div[2]/div[1]/div[2]/div/div/div/div/div/div[2]/div[1]/div[1]/div/div/div[1]/input").click()
                time.sleep(2)
                self.driver.find_element(By.XPATH,
                                         "/html/body/div[1]/div/div/div/div[2]/div[1]/div[2]/div/div/div/div/div/div[2]/div[1]/div[1]/div/div/div[1]/input").send_keys(
                    country_code)
                time.sleep(2)
                self.driver.find_element(By.XPATH, "/html/body/div[6]/div/div").click()
                # china_option = self.wait.until(EC.element_to_be_clickable((By.XPATH, "//div[contains(@class, 'css-cqcgee')]//div[contains(text(), '+86')]")))
                time.sleep(2)
            except Exception as e:
                print("无法找到国家区号选项")
                print(e)

        # 定位手机号输入框
        phone_input = self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='手机号']")))
        phone_input.clear()
        phone_input.send_keys(phone)

        # 点击发送验证码按钮
        try:
            send_code_btn = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, ".css-uyobdj")))
            send_code_btn.click()
        except:
            # 尝试其他可能的选择器
            try:
                send_code_btn = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, ".css-1vfl29")))
                send_code_btn.click()
            except:
                try:
                    send_code_btn = self.wait.until(
                        EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'发送验证码')]")))
                    send_code_btn.click()
                except:
                    print("无法找到发送验证码按钮")

        # 输入验证码
        verification_code = input("请输入验证码: ")
        code_input = self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='验证码']")))
        code_input.clear()
        code_input.send_keys(verification_code)

        # 点击登录按钮
        login_button = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, ".beer-login-btn")))
        login_button.click()

        # 等待登录成功,获取token
        time.sleep(3)
        # 保存cookies
        
        self._save_cookies()

        # 关闭浏览器
        # self.driver.quit()

        # print(f"获取到的token: {token}")

        # if token:
        #     self._save_token(token)
        #     self.token = token
        # else:
        #     print("未能获取到token")

    def post_article(self, title, content, images=None):
        """发布文章
        Args:
            title: 文章标题
            content: 文章内容
            images: 图片路径列表
        """
        # 如果token失效则重新登录

        # 设置token
        # self.driver.execute_script(f'localStorage.setItem("token", "{self.token}")')
        #time.sleep(3)
        #print("点击发布按钮")
        # 点击发布按钮
        publish_btn = self.wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, ".btn.el-tooltip__trigger.el-tooltip__trigger")))
        publish_btn.click()

        # 如果是发布视频，则不操作这一步
        # 切换到上传图文
        time.sleep(3)
        tabs = self.driver.find_elements(By.CSS_SELECTOR, ".creator-tab")
        if len(tabs) > 1:
            tabs[1].click()
        time.sleep(2)
        # # 输入标题和内容
        # title_input = self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".title-input")))
        # content_input = self.driver.find_element(By.CSS_SELECTOR, ".content-input")

        # title_input.send_keys(title)
        # content_input.send_keys(content)

        # 上传图片
        if images:
            upload_input = self.driver.find_element(By.CSS_SELECTOR, ".upload-input")
            # 将所有图片路径用\n连接成一个字符串一次性上传
            upload_input.send_keys('\n'.join(images))
            time.sleep(1)
        time.sleep(2)
        self._fill_title(title)

        print(content)
        self._fill_content(content)
        # 发布
        time.sleep(2)
        submit_btn = self.driver.find_element(By.CSS_SELECTOR, ".publishBtn")

        submit_btn.click()
        print('发布成功')
        time.sleep(2)

    def post_video_article(self, title, content, videos=None):
        """发布文章
        Args:
            title: 文章标题
            content: 文章内容
            videos: 视频路径列表
        """
        # 如果token失效则重新登录

        # 设置token
        # self.driver.execute_script(f'localStorage.setItem("token", "{self.token}")')
        time.sleep(3)
        #print("点击发布按钮")
        # 点击发布按钮
        publish_btn = self.wait.until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, ".btn.el-tooltip__trigger.el-tooltip__trigger")))
        publish_btn.click()

        # 如果是发布视频，则不操作这一步
        # 切换到上传图文
        time.sleep(3)
        # # 输入标题和内容
        # title_input = self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".title-input")))
        # content_input = self.driver.find_element(By.CSS_SELECTOR, ".content-input")

        # title_input.send_keys(title)
        # content_input.send_keys(content)

        # 上传图片
        if videos:
            upload_input = self.driver.find_element(By.CSS_SELECTOR, ".upload-input")
            # 将所有图片路径用\n连接成一个字符串一次性上传
            upload_input.send_keys('\n'.join(videos))
            time.sleep(1)
        time.sleep(3)
        self._fill_title(title)

        print(content)
        self._fill_content(content)
        # 发布
        time.sleep(6)
        submit_btn = self.driver.find_element(By.CSS_SELECTOR, ".publishBtn")

        submit_btn.click()
        print('发布成功')
        time.sleep(3)


    def close(self):
        """关闭浏览器"""
        self.driver.quit()

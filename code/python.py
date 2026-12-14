__id__ = "auto_scroll"
__name__ = "Auto Scroll"
__description__ = "Автоматическая прокрутка сообщений в чатах.\n\nАктивация: (⋮) → Плагины → Auto Scroll в любом чате."
__author__ = "@itNotMax - @MaxExteraPlugins"
__icon__ = "MaxExteraPluginsStickers/17"
__version__ = "1.2.5"
__min_version__ = "12.10.6"
__app_version__ = ">=12.5.1"
__sdk_version__ = ">=1.4.3.3"

from typing import Any, Dict, List

from android.graphics import Color, PorterDuff, PorterDuffColorFilter, Typeface
from android.util import TypedValue
from android.view import Gravity, MotionEvent, View
from android.widget import FrameLayout, ImageView, LinearLayout, TextView

from android.os import Bundle

from org.telegram.messenger import AndroidUtilities, ChatObject, MessagesController, R as R_tg
from org.telegram.messenger.browser import Browser
from org.telegram.ui import ChatActivity

from base_plugin import BasePlugin, MenuItemData, MenuItemType
from android_utils import R, OnClickListener, run_on_ui_thread
from hook_utils import get_private_field
from client_utils import get_last_fragment
from ui.alert import AlertDialogBuilder
from ui.settings import Header, Text

from java import dynamic_proxy, jclass, jlong

_JavaSystem = jclass("java.lang.System")


def _c(color):
    if color > 0x7FFFFFFF:
        color -= 0x100000000
    return int(color)


COLOR_BG = _c(0xCC1B1B1B)
COLOR_STROKE = _c(0x33FFFFFF)
COLOR_DIVIDER = _c(0x33FFFFFF)
COLOR_BLUE = _c(0xFF64B5F6)
COLOR_RED = _c(0xFFFF6B6B)

DELAY_OPTIONS = [1, 2, 3, 5, 7, 10]
SCROLL_INTERVAL = 16
BOTTOM_PAUSE_TICKS = 30
WATCHER_INTERVAL = 500



# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================

# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================

# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================

# ============================================================
# MaxExteraPlugins Shared Author & Channel Subscription Module
# ============================================================
class AuthorChannelHelper:
    CONFIG_URL = "https://raw.githubusercontent.com/MaxExteraPlugins/config/main/links.json"

    DEFAULT_LINKS = {
        "channel_username": "MaxExteraPlugins",
        "channel_url": "https://t.me/MaxExteraPlugins",
        "header": {"ru": "MaxExteraPlugins", "en": "MaxExteraPlugins"},
        "buttons": [
            {"title": {"ru": "Канал автора", "en": "Author's Channel"}, "icon": "msg_channel", "url": "https://t.me/MaxExteraPlugins"},
            {"title": {"ru": "Поддержать автора", "en": "Support author"}, "icon": "msg_share", "url": "https://t.me/itNotMax"},
            {"title": {"ru": "Сообщить о баге", "en": "Report a bug"}, "icon": "msg_help", "url": "https://t.me/itNotMax"}
        ]
    }

    _TEXTS = {
        "install_card_title": {"ru": "Подпишитесь на канал", "en": "Subscribe to channel"},
        "install_card_msg": {
            "ru": (
                "Мы делаем плагины бесплатными и доступными для всех: пожалуйста, "
                "поддержите нас подпиской на официальный канал @MaxExteraPlugins.\n\n"
                "Там публикуются обновления, важные новости и анонсы новых плагинов."
            ),
            "en": (
                "We keep our plugins free and accessible for everyone: please "
                "support us by subscribing to our official channel @MaxExteraPlugins.\n\n"
                "Updates, news, and new plugin announcements are published there."
            )
        },
        "open_channel_btn": {"ru": "Перейти на канал", "en": "Open channel"},
        "remind_later_btn": {"ru": "Напомнить позже", "en": "Remind later"},
        "never_show_btn": {"ru": "Больше не показывать", "en": "Don't show again"},
        "sub_thank_you": {"ru": "Спасибо за подписку на наш канал!", "en": "Thank you for subscribing to our channel!"},
        "settings_channel": {"ru": "Канал автора", "en": "Author's Channel"},
        "settings_donate": {"ru": "Поддержать автора", "en": "Support author"},
        "settings_bug_report": {"ru": "Сообщить о баге", "en": "Report a bug"}
    }

    @classmethod
    def is_ru(cls) -> bool:
        try:
            from org.telegram.messenger import LocaleController
            lang = str(LocaleController.getInstance().getCurrentLocale().getLanguage() or "").lower()
            return lang in ("ru", "be", "uk", "kk")
        except Exception:
            return True

    @classmethod
    def tr(cls, key: str) -> str:
        entry = cls._TEXTS.get(key, {})
        return entry.get("ru" if cls.is_ru() else "en", entry.get("en", key))

    def __init__(self, plugin, icon_sticker=None):
        self.plugin = plugin
        self.icon_sticker = icon_sticker or getattr(plugin, "__icon__", "MaxExteraPluginsStickers/1")
        self._stopped = False
        self._active_dialog = None

    def on_load(self):
        self._stopped = False
        self._active_dialog = None
        self._load_remote_links_async()
        self._check_initial_subscription_flow()

    def on_event(self, event_type):
        try:
            if self._stopped or self.plugin.get_setting("was_subscribed", False):
                return
            name = str(event_type).upper()
            if name.endswith("START") or name.endswith("RESUME"):
                def _bg_check():
                    try:
                        if self._stopped or self.plugin.get_setting("was_subscribed", False):
                            return
                        if self.is_subscribed():
                            def _ui_done():
                                if self._stopped:
                                    return
                                self.plugin.set_setting("was_subscribed", True)
                                self._dismiss_active_dialog()
                                self._notify_subscribed()
                            from android_utils import run_on_ui_thread
                            run_on_ui_thread(_ui_done)
                    except Exception:
                        pass
                from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
                run_on_queue(_bg_check, EXTERNAL_NETWORK_QUEUE)
        except Exception:
            pass

    def on_unload(self):
        self._stopped = True
        self._dismiss_active_dialog()

    def is_allowed(self) -> bool:
        return True

    def _get_links(self) -> dict:
        raw = self.plugin.get_setting("remote_links_cache", None)
        if raw:
            try:
                import json
                data = json.loads(raw)
                if isinstance(data, dict): return data
            except Exception:
                pass
        return self.DEFAULT_LINKS

    def _load_remote_links_async(self):
        def worker():
            try:
                if self._stopped:
                    return
                import time, urllib.request, json
                now = int(time.time())
                last_ts = int(self.plugin.get_setting("remote_links_cache_ts", 0) or 0)
                if now - last_ts < 21600 and self.plugin.get_setting("remote_links_cache", None):
                    if not int(self.plugin.get_setting("resolved_channel_id", 0) or 0):
                        links = self._get_links()
                        self._resolve_channel_in_telegram(links.get("channel_username", "MaxExteraPlugins"))
                    return
                req = urllib.request.Request(self.CONFIG_URL, headers={"User-Agent": "MaxExteraPlugins"})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    if resp.status == 200 and not self._stopped:
                        data = json.loads(resp.read().decode("utf-8"))
                        if isinstance(data, dict):
                            self.plugin.set_setting("remote_links_cache", json.dumps(data))
                            self.plugin.set_setting("remote_links_cache_ts", now)
                            self._resolve_channel_in_telegram(data.get("channel_username", "MaxExteraPlugins"))
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(worker, EXTERNAL_NETWORK_QUEUE)

    def _open_url(self, url: str, view=None):
        try:
            from org.telegram.messenger.browser import Browser
            from org.telegram.messenger import ApplicationLoader
            from client_utils import get_last_fragment
            ctx = None
            if view is not None:
                ctx = view.getContext()
            if ctx is None:
                frag = get_last_fragment()
                if frag is not None:
                    ctx = frag.getParentActivity()
            if ctx is None:
                ctx = ApplicationLoader.applicationContext
            Browser.openUrl(ctx, url)
        except Exception:
            pass

    def _resolve_channel_in_telegram(self, username: str):
        try:
            from org.telegram.messenger import UserConfig, MessagesController
            from org.telegram.tgnet import TLRPC, ConnectionsManager
            from client_utils import RequestCallback
            clean_user = str(username or "").lstrip("@")
            if not clean_user:
                return
            acc = int(UserConfig.selectedAccount)
            mc = MessagesController.getInstance(acc)
            if not mc: return
            req = TLRPC.TL_contacts_resolveUsername()
            req.username = clean_user
            helper_ref = self
            def _on_resolved(response, error):
                try:
                    if helper_ref._stopped or error is not None or response is None:
                        return
                    chats = getattr(response, "chats", None)
                    if chats is not None and chats.size() > 0:
                        try:
                            MessagesController.getInstance(acc).putChats(chats, False)
                        except Exception:
                            pass
                        c = chats.get(0)
                        cid = getattr(c, "id", 0)
                        if cid > 0:
                            helper_ref.plugin.set_setting("resolved_channel_id", int(cid))
                except Exception:
                    pass
            ConnectionsManager.getInstance(acc).sendRequest(req, RequestCallback(_on_resolved, acc))
        except Exception:
            pass

    def is_subscribed(self) -> bool:
        try:
            from org.telegram.messenger import UserConfig, MessagesController, MessagesStorage
            from java.lang import Long as JLong
            links = self._get_links()
            target = str(links.get("channel_username", "MaxExteraPlugins") or "MaxExteraPlugins").lower().lstrip("@")
            saved_cid = int(self.plugin.get_setting("resolved_channel_id", 0) or 0)

            for acc in range(UserConfig.MAX_ACCOUNT_COUNT):
                try:
                    uconf = UserConfig.getInstance(acc)
                    if not uconf.isClientActivated():
                        continue

                    mc = MessagesController.getInstance(acc)
                    storage = MessagesStorage.getInstance(acc)

                    # 1. In-memory check by resolved_channel_id
                    if saved_cid and mc is not None:
                        try:
                            c = mc.getChat(JLong(saved_cid))
                            if c is not None:
                                left = bool(getattr(c, "left", True))
                                kicked = bool(getattr(c, "kicked", False))
                                if not left and not kicked:
                                    return True
                        except Exception:
                            pass

                    # 2. In-memory check by username
                    if mc is not None:
                        try:
                            chat = mc.getUserOrChat(target)
                            if chat is not None:
                                cid = int(getattr(chat, "id", 0) or 0)
                                if cid and not saved_cid:
                                    saved_cid = cid
                                    self.plugin.set_setting("resolved_channel_id", cid)
                                left = bool(getattr(chat, "left", True))
                                kicked = bool(getattr(chat, "kicked", False))
                                if not left and not kicked:
                                    return True
                        except Exception:
                            pass

                    # 3. In-memory dialogs check
                    if mc is not None:
                        try:
                            dialog_lists = []
                            d_chan = getattr(mc, "dialogsChannelsOnly", None)
                            if d_chan is not None and d_chan.size() > 0:
                                dialog_lists.append(d_chan)
                            d_all = mc.getAllDialogs() if hasattr(mc, "getAllDialogs") else getattr(mc, "allDialogs", None)
                            if d_all is not None and d_all.size() > 0:
                                dialog_lists.append(d_all)

                            for d_list in dialog_lists:
                                limit = min(d_list.size(), 300)
                                for i in range(limit):
                                    d = d_list.get(i)
                                    did = getattr(d, "id", 0)
                                    if did < 0:
                                        cid = -did
                                        if saved_cid and cid == saved_cid:
                                            c = mc.getChat(JLong(cid))
                                            if c is not None:
                                                left = bool(getattr(c, "left", True))
                                                kicked = bool(getattr(c, "kicked", False))
                                                if not left and not kicked:
                                                    return True
                                        else:
                                            c = mc.getChat(JLong(cid))
                                            if c is not None:
                                                uname = str(getattr(c, "username", "") or "").lower()
                                                if uname == target:
                                                    if not saved_cid:
                                                        saved_cid = cid
                                                        self.plugin.set_setting("resolved_channel_id", cid)
                                                    left = bool(getattr(c, "left", True))
                                                    kicked = bool(getattr(c, "kicked", False))
                                                    if not left and not kicked:
                                                        return True
                        except Exception:
                            pass

                    # 4. Storage check (SQLite on disk)
                    if storage is not None:
                        if saved_cid:
                            try:
                                if storage.containsLocalDialog(JLong(-saved_cid)):
                                    c_sync = storage.getChatSync(JLong(saved_cid))
                                    if c_sync is not None:
                                        left = bool(getattr(c_sync, "left", True))
                                        kicked = bool(getattr(c_sync, "kicked", False))
                                        if not left and not kicked:
                                            return True
                                    else:
                                        return True
                            except Exception:
                                pass

                        try:
                            db = storage.getDatabase()
                            if db is not None:
                                if saved_cid:
                                    try:
                                        cur = db.queryFinalized("SELECT did FROM dialogs WHERE did = ?", [JLong(-saved_cid)])
                                        if cur is not None:
                                            has_row = bool(cur.next())
                                            cur.dispose()
                                            if has_row:
                                                return True
                                    except Exception:
                                        pass

                                pass
                        except Exception:
                            pass
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def prepend_settings(self, original_items=None) -> list:
        from ui.settings import Header, Text, Divider

        if original_items and any(getattr(x, "text", "") == "MaxExteraPlugins" for x in original_items if type(x).__name__ == "Header"):
            return original_items

        links = self._get_links()
        buttons_config = links.get("buttons")

        author_items = []
        if isinstance(buttons_config, list):
            for btn in buttons_config:
                if not isinstance(btn, dict): continue
                raw_url = btn.get("url")
                if isinstance(raw_url, dict):
                    keys = [
                        getattr(self.plugin, "id", None),
                        globals().get("__id__", None),
                        globals().get("__name__", None),
                        self.plugin.__class__.__name__
                    ]
                    keys += [k.lower() for k in keys if isinstance(k, str)]
                    resolved_url = ""
                    for k in keys:
                        if k and k in raw_url:
                            resolved_url = str(raw_url[k] or "").strip()
                            if resolved_url:
                                break
                    url = resolved_url
                elif isinstance(raw_url, str):
                    url = raw_url.strip()
                else:
                    url = ""

                if not url: continue

                title_data = btn.get("title")
                if isinstance(title_data, dict):
                    title = title_data.get("ru" if self.is_ru() else "en") or title_data.get("en") or title_data.get("ru") or ""
                elif isinstance(title_data, str) and title_data:
                    title = title_data
                else:
                    title = btn.get("title_ru" if self.is_ru() else "title_en") or btn.get("title_ru") or btn.get("title_en") or ""

                if not title: continue
                icon = str(btn.get("icon") or "msg_channel").strip()

                def make_click(u):
                    return lambda v=None: self._open_url(u, v)

                author_items.append(Text(text=title, icon=icon, on_click=make_click(url)))
        else:
            for k, text_key, icon_name in [
                ("channel_url", "settings_channel", "msg_channel"),
                ("donate_url", "settings_donate", "msg_share"),
                ("bug_report_url", "settings_bug_report", "msg_help")
            ]:
                u = str(links.get(k) or "").strip()
                if u:
                    author_items.append(Text(text=self.tr(text_key), icon=icon_name, on_click=lambda v=None, target_u=u: self._open_url(target_u, v)))

        res = []
        if author_items:
            hdr = links.get("header") or "MaxExteraPlugins"
            if isinstance(hdr, dict):
                hdr_text = hdr.get("ru" if self.is_ru() else "en") or hdr.get("ru") or hdr.get("en") or "MaxExteraPlugins"
            else:
                hdr_text = str(hdr)
            res.append(Header(text=hdr_text))
            res.extend(author_items)
            res.append(Divider())

        if original_items:
            res.extend(original_items)
        return res

    def _dismiss_active_dialog(self):
        try:
            if self._active_dialog is not None:
                self._active_dialog.dismiss()
        except Exception:
            pass
        self._active_dialog = None

    def _is_dialog_active(self) -> bool:
        try:
            if self._active_dialog is not None:
                dlg = self._active_dialog.get_dialog() if hasattr(self._active_dialog, "get_dialog") else self._active_dialog
                return bool(dlg is not None and dlg.isShowing())
        except Exception:
            pass
        return False

    def _notify_subscribed(self):
        try:
            from ui.bulletin import BulletinHelper
            BulletinHelper.show_success(self.tr("sub_thank_you"))
        except Exception:
            pass

    def _check_initial_subscription_flow(self):
        def flow():
            try:
                if self._stopped or self.plugin.get_setting("never_show_sub_prompt", False):
                    return

                current_ver = str(getattr(self.plugin, "__version__", globals().get("__version__", "1.0.0")) or "1.0.0")
                last_prompted_ver = self.plugin.get_setting("last_prompted_version", None)

                # Only show on install (last_prompted_ver is None) or update (last_prompted_ver != current_ver)
                if last_prompted_ver is not None and str(last_prompted_ver) == current_ver:
                    return

                if self.is_subscribed():
                    self.plugin.set_setting("last_prompted_version", current_ver)
                    self.plugin.set_setting("was_subscribed", True)
                    return

                if not self._stopped:
                    self._show_subscription_prompt(current_ver)
            except Exception:
                pass
        from client_utils import run_on_queue, EXTERNAL_NETWORK_QUEUE
        run_on_queue(flow, EXTERNAL_NETWORK_QUEUE, 1500)

    def _create_card_content(self, act, title_text, message_text):
        try:
            from android.widget import LinearLayout, TextView, ImageView
            from android.view import Gravity
            from org.telegram.messenger import AndroidUtilities
            from org.telegram.ui.ActionBar import Theme

            dp = AndroidUtilities.dp

            layout = LinearLayout(act)
            layout.setOrientation(LinearLayout.VERTICAL)
            layout.setGravity(Gravity.CENTER_HORIZONTAL)
            layout.setPadding(dp(24), dp(20), dp(24), dp(10))

            sticker_drawable = None
            if self.icon_sticker:
                try:
                    import client_utils as _cu
                    _csd_fn = getattr(_cu, "create_sticker_drawable", None)
                    if callable(_csd_fn):
                        sticker_drawable = _csd_fn(self.icon_sticker, dp(120), dp(120))
                except Exception:
                    pass

            if sticker_drawable is not None:
                iv = ImageView(act)
                iv.setImageDrawable(sticker_drawable)
                lp_iv = LinearLayout.LayoutParams(dp(120), dp(120))
                lp_iv.gravity = Gravity.CENTER_HORIZONTAL
                lp_iv.bottomMargin = dp(14)
                layout.addView(iv, lp_iv)

            if title_text:
                tt = TextView(act)
                tt.setText(title_text)
                tt.setTextSize(19.0)
                tt.setTypeface(AndroidUtilities.bold())
                tt.setTextColor(Theme.getColor(Theme.key_dialogTextBlack))
                tt.setGravity(Gravity.CENTER_HORIZONTAL)
                lp_t = LinearLayout.LayoutParams(-1, -2)
                lp_t.bottomMargin = dp(8)
                layout.addView(tt, lp_t)

            if message_text:
                mt = TextView(act)
                mt.setText(message_text)
                mt.setTextSize(15.0)
                mt.setTextColor(Theme.getColor(Theme.key_dialogTextBlack))
                mt.setLineSpacing(float(dp(3)), 1.0)
                mt.setGravity(Gravity.CENTER_HORIZONTAL)
                lp_m = LinearLayout.LayoutParams(-1, -2)
                mt.setLayoutParams(lp_m)
                layout.addView(mt)

            return layout
        except Exception:
            return None

    def _show_subscription_prompt(self, current_ver: str):
        def show():
            try:
                if self._stopped or self._is_dialog_active(): return
                from client_utils import get_last_fragment
                frag = get_last_fragment()
                if not frag: return
                act = frag.getParentActivity()
                if not act: return

                links = self._get_links()
                url = links.get("channel_url", "https://t.me/MaxExteraPlugins")

                from ui.alert import AlertDialogBuilder
                b = AlertDialogBuilder(act)
                content = self._create_card_content(act, self.tr("install_card_title"), self.tr("install_card_msg"))
                if content is not None:
                    b.set_view(content)
                else:
                    b.set_title(self.tr("install_card_title"))
                    b.set_message(self.tr("install_card_msg"))

                def on_open_channel(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("last_prompted_version", current_ver)
                    self._open_url(url)

                def on_remind_later(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("last_prompted_version", current_ver)

                def on_never_show(dialog, which):
                    self._dismiss_active_dialog()
                    self.plugin.set_setting("never_show_sub_prompt", True)
                    self.plugin.set_setting("last_prompted_version", current_ver)

                b.set_positive_button(self.tr("open_channel_btn"), on_open_channel)
                b.set_neutral_button(self.tr("remind_later_btn"), on_remind_later)
                b.set_negative_button(self.tr("never_show_btn"), on_never_show)

                def on_dismiss(builder):
                    self.plugin.set_setting("last_prompted_version", current_ver)
                try:
                    b.set_on_dismiss_listener(on_dismiss)
                except Exception:
                    pass

                self._active_dialog = b.show()
                self.plugin.set_setting("last_prompted_version", current_ver)
            except Exception:
                pass
        from android_utils import run_on_ui_thread
        run_on_ui_thread(show)

class AutoScrollPlugin(BasePlugin):
    def on_app_event(self, event_type):
        if hasattr(self, "_author_helper"):
            self._author_helper.on_event(event_type)

    def on_plugin_load(self):
        self._author_helper = AuthorChannelHelper(self, icon_sticker="MaxExteraPluginsStickers/17")
        self._author_helper.on_load()
        self._overlay = None
        self._overlay_parent = None
        self._scrolling = False
        self._speed = 3
        self._direction = 1
        self._runnable = None
        self._chat_list_view = None
        self._fragment = None
        self._speed_label = None
        self._btn_play = None
        self._btn_up = None
        self._btn_down = None
        self._touch_held = False
        self._touch_listener = None
        self._end_reached_count = 0
        self._active = False
        self._panel = None
        self._watcher = None
        self._last_fragment_id = None

        if self.get_setting("remember_speed", False):
            saved = self.get_setting("last_speed", 3)
            if isinstance(saved, int) and 1 <= saved <= 30:
                self._speed = saved

        self.add_menu_item(
            MenuItemData(
                menu_type=MenuItemType.CHAT_ACTION_MENU,
                text="Auto Scroll",
                on_click=self._on_menu_click,
                icon="msg_autodelete",
                item_id="auto_scroll_toggle",
            )
        )

    def _open_url(self, url):
        try:
            frag = get_last_fragment()
            if frag is not None:
                activity = frag.getParentActivity()
                if activity is not None:
                    Browser.openUrl(activity, url)
        except Exception:
            pass

    def create_settings(self):
        try:
            items = self._inner_create_settings()
        except Exception:
            items = []
        if hasattr(self, '_author_helper'):
            return self._author_helper.prepend_settings(items)
        return items

    def _inner_create_settings(self):
        return [
            Header(text="Информация"),
            Text(
                text="Документация",
                subtext="Как пользоваться плагином",
                icon="msg_help",
                on_click=lambda v: self._open_url("https://telegra.ph/Dokumentaciya-k-plaginu-Auto-Scroll-06-24"),
            ),
            Text(
                text="Канал автора",
                subtext="@MaxExteraPlugins",
                icon="msg_channel",
                on_click=lambda v: self._open_url("https://t.me/MaxExteraPlugins"),
            ),
        ]

    def on_plugin_unload(self):
        if hasattr(self, "_author_helper"):
            self._author_helper.on_unload()
        self._active = False
        self._stop_scroll()
        self._stop_watcher()
        self._remove_overlay()

    def _on_menu_click(self, context: Dict[str, Any]):
        fragment = context.get("fragment")
        if not isinstance(fragment, ChatActivity):
            return
        if self._active:
            self._active = False
            self._stop_scroll()
            self._stop_watcher()
            self._remove_overlay()
            return
        self._active = True
        self._fragment = fragment
        self._last_fragment_id = _JavaSystem.identityHashCode(fragment)
        run_on_ui_thread(lambda: self._show_overlay(fragment, auto_start=True))

    def _start_watcher(self):
        self._stop_watcher()
        if not self._active:
            return

        def check():
            if not self._active:
                return
            try:
                frag = get_last_fragment()
                if isinstance(frag, ChatActivity):
                    frag_id = _JavaSystem.identityHashCode(frag)
                    if frag_id != self._last_fragment_id:
                        self._last_fragment_id = frag_id
                        self._stop_scroll()
                        self._detach_touch_listener()
                        self._remove_overlay_view()
                        run_on_ui_thread(lambda f=frag: self._show_overlay(f, auto_start=False))
                else:
                    if self._last_fragment_id is not None or self._scrolling or self._overlay is not None:
                        self._last_fragment_id = None
                        self._stop_scroll()
                        self._detach_touch_listener()
                        self._remove_overlay_view()
                        self._fragment = None
            except Exception:
                pass
            if self._active and self._watcher is not None:
                AndroidUtilities.runOnUIThread(self._watcher, WATCHER_INTERVAL)

        w = R(check)
        self._watcher = w
        AndroidUtilities.runOnUIThread(w, WATCHER_INTERVAL)

    def _stop_watcher(self):
        if self._watcher is not None:
            try:
                AndroidUtilities.cancelRunOnUIThread(self._watcher)
            except Exception:
                pass
            self._watcher = None

    def _get_nav_delay_ticks(self):
        secs = self.get_setting("nav_delay", 3)
        if not isinstance(secs, int) or secs < 1:
            secs = 3
        return int(secs * 1000 / SCROLL_INTERVAL)

    def _show_overlay(self, fragment, auto_start=True):
        try:
            ctx = fragment.getParentActivity()
            if ctx is None:
                return

            content_view = fragment.getFragmentView()
            if content_view is None:
                return

            chat_list = None
            try:
                chat_list = fragment.getChatListView()
            except Exception:
                pass
            if chat_list is None:
                chat_list = get_private_field(fragment, "chatListView")
            if chat_list is None:
                return
            self._chat_list_view = chat_list
            self._fragment = fragment
            self._last_fragment_id = _JavaSystem.identityHashCode(fragment)
            self._end_reached_count = 0
            self._attach_touch_listener(chat_list)

            container = FrameLayout(ctx)
            container.setClickable(False)
            container.setFocusable(False)

            panel = LinearLayout(ctx)
            panel.setOrientation(LinearLayout.HORIZONTAL)
            panel.setGravity(Gravity.CENTER_VERTICAL)
            panel.setPadding(
                AndroidUtilities.dp(14),
                AndroidUtilities.dp(8),
                AndroidUtilities.dp(14),
                AndroidUtilities.dp(8),
            )

            bg = jclass("android.graphics.drawable.GradientDrawable")()
            bg.setShape(0)
            bg.setCornerRadius(float(AndroidUtilities.dp(28)))
            bg.setColor(COLOR_BG)
            bg.setStroke(AndroidUtilities.dp(1), COLOR_STROKE)
            panel.setBackground(bg)
            panel.setElevation(float(AndroidUtilities.dp(6)))
            self._panel = panel

            btn_play = self._make_text_button(ctx, "▶", self._on_play_click)
            self._btn_play = btn_play
            panel.addView(btn_play, self._btn_lp())

            divider1 = self._make_divider(ctx)
            panel.addView(divider1)

            btn_up = self._make_text_button(ctx, "▲", self._on_up_click)
            self._btn_up = btn_up
            panel.addView(btn_up, self._btn_lp())

            btn_down = self._make_text_button(ctx, "▼", self._on_down_click)
            self._btn_down = btn_down
            panel.addView(btn_down, self._btn_lp())

            self._highlight_direction()

            divider2 = self._make_divider(ctx)
            panel.addView(divider2)

            btn_minus = self._make_text_button(ctx, "−", self._on_minus_click)
            panel.addView(btn_minus, self._btn_lp())

            speed_label = TextView(ctx)
            speed_label.setText(str(self._speed))
            speed_label.setTextColor(Color.WHITE)
            speed_label.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 14)
            speed_label.setTypeface(Typeface.DEFAULT_BOLD)
            speed_label.setGravity(Gravity.CENTER)
            speed_label.setMinWidth(AndroidUtilities.dp(24))
            self._speed_label = speed_label
            panel.addView(speed_label, LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT,
                LinearLayout.LayoutParams.WRAP_CONTENT,
            ))

            btn_plus = self._make_text_button(ctx, "+", self._on_plus_click)
            panel.addView(btn_plus, self._btn_lp())

            divider3 = self._make_divider(ctx)
            panel.addView(divider3)

            btn_settings = self._make_text_button(ctx, "⚙", self._on_settings_click)
            panel.addView(btn_settings, self._btn_lp())

            divider4 = self._make_divider(ctx)
            panel.addView(divider4)

            btn_close = self._make_text_button(ctx, "✕", self._on_close_click)
            btn_close.setTextColor(COLOR_RED)
            panel.addView(btn_close, self._btn_lp())

            fl_params = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT,
                FrameLayout.LayoutParams.WRAP_CONTENT,
            )
            fl_params.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL
            fl_params.topMargin = AndroidUtilities.dp(8)
            container.addView(panel, fl_params)

            overlay_params = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT,
            )

            parent = content_view
            if isinstance(parent, FrameLayout):
                parent.addView(container, overlay_params)
            else:
                p = parent.getParent()
                while p is not None:
                    if isinstance(p, FrameLayout):
                        parent = p
                        break
                    try:
                        p = p.getParent()
                    except Exception:
                        break
                if isinstance(parent, FrameLayout):
                    parent.addView(container, overlay_params)
                else:
                    return

            self._overlay = container
            self._overlay_parent = parent

            self._scrolling = auto_start
            self._update_play_button()
            if auto_start:
                self._start_scroll()

            self._start_watcher()
        except Exception as e:
            self.log(f"AutoScroll overlay error: {e}")

    def _attach_touch_listener(self, chat_list):
        plugin = self

        class ScrollTouchListener(dynamic_proxy(View.OnTouchListener)):
            def onTouch(self, v, event):
                action = event.getActionMasked()
                if action == MotionEvent.ACTION_DOWN:
                    plugin._touch_held = True
                    plugin._cancel_runnable()
                elif action == MotionEvent.ACTION_UP or action == MotionEvent.ACTION_CANCEL:
                    plugin._touch_held = False
                    if plugin._scrolling:
                        plugin._start_scroll()
                return False

        self._touch_listener = ScrollTouchListener()
        chat_list.setOnTouchListener(self._touch_listener)

    def _detach_touch_listener(self):
        if self._chat_list_view is not None:
            try:
                self._chat_list_view.setOnTouchListener(None)
            except Exception:
                pass
        self._touch_listener = None
        self._touch_held = False

    def _make_text_button(self, ctx, text, callback):
        tv = TextView(ctx)
        tv.setText(text)
        tv.setTextColor(Color.WHITE)
        tv.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 17)
        tv.setTypeface(Typeface.DEFAULT_BOLD)
        tv.setGravity(Gravity.CENTER)
        tv.setMinWidth(AndroidUtilities.dp(32))
        tv.setMinHeight(AndroidUtilities.dp(32))
        tv.setOnClickListener(OnClickListener(lambda v: callback()))
        return tv

    def _make_divider(self, ctx):
        d = View(ctx)
        d.setBackgroundColor(COLOR_DIVIDER)
        lp = LinearLayout.LayoutParams(AndroidUtilities.dp(1), AndroidUtilities.dp(20))
        lp.leftMargin = AndroidUtilities.dp(4)
        lp.rightMargin = AndroidUtilities.dp(4)
        d.setLayoutParams(lp)
        return d

    def _btn_lp(self):
        lp = LinearLayout.LayoutParams(
            LinearLayout.LayoutParams.WRAP_CONTENT,
            AndroidUtilities.dp(32),
        )
        return lp

    def _on_play_click(self):
        self._scrolling = not self._scrolling
        self._update_play_button()
        if self._scrolling:
            self._end_reached_count = 0
            self._start_scroll()
        else:
            self._stop_scroll()

    def _on_up_click(self):
        self._direction = -1
        self._highlight_direction()

    def _on_down_click(self):
        self._direction = 1
        self._highlight_direction()

    def _highlight_direction(self):
        if self._btn_up is not None and self._btn_down is not None:
            if self._direction == -1:
                self._btn_up.setTextColor(COLOR_BLUE)
                self._btn_down.setTextColor(Color.WHITE)
            else:
                self._btn_up.setTextColor(Color.WHITE)
                self._btn_down.setTextColor(COLOR_BLUE)

    def _on_settings_click(self):
        run_on_ui_thread(lambda: self._show_settings_dialog())

    def _show_settings_dialog(self):
        fragment = self._fragment
        if fragment is None:
            return
        activity = fragment.getParentActivity()
        if activity is None:
            return

        remember = self.get_setting("remember_speed", False)
        auto_nav = self.get_setting("auto_navigate", False)
        nav_delay = self.get_setting("nav_delay", 3)

        items = [
            ("☑" if remember else "☐") + "  Запоминать скорость",
            ("☑" if auto_nav else "☐") + "  Авто-переход к следующему чату",
            "Задержка перед переходом: " + str(nav_delay) + " сек",
        ]

        plugin = self

        def on_click(bld, which):
            if which == 0:
                new_val = not remember
                plugin.set_setting("remember_speed", new_val)
                if new_val:
                    plugin.set_setting("last_speed", plugin._speed)
                bld.dismiss()
                run_on_ui_thread(lambda: plugin._show_settings_dialog())
            elif which == 1:
                plugin.set_setting("auto_navigate", not auto_nav)
                bld.dismiss()
                run_on_ui_thread(lambda: plugin._show_settings_dialog())
            elif which == 2:
                bld.dismiss()
                run_on_ui_thread(lambda: plugin._show_delay_picker(activity))

        builder = AlertDialogBuilder(activity)
        builder.set_title("Auto Scroll")
        builder.set_items(items, on_click)
        builder.set_negative_button("Закрыть", lambda b, w: b.dismiss())
        builder.show()

    def _show_delay_picker(self, activity):
        current = self.get_setting("nav_delay", 3)
        items = [("● " if d == current else "○ ") + str(d) + " сек" for d in DELAY_OPTIONS]
        plugin = self

        def on_pick(bld, which):
            plugin.set_setting("nav_delay", DELAY_OPTIONS[which])
            bld.dismiss()
            run_on_ui_thread(lambda: plugin._show_settings_dialog())

        builder = AlertDialogBuilder(activity)
        builder.set_title("Задержка перехода")
        builder.set_items(items, on_pick)
        builder.set_negative_button("Отмена", lambda b, w: (b.dismiss(), run_on_ui_thread(lambda: plugin._show_settings_dialog())))
        builder.show()

    def _save_speed(self):
        if self.get_setting("remember_speed", False):
            self.set_setting("last_speed", self._speed)

    def _on_minus_click(self):
        if self._speed > 1:
            self._speed -= 1
            self._update_speed_label()
            self._save_speed()

    def _on_plus_click(self):
        if self._speed < 30:
            self._speed += 1
            self._update_speed_label()
            self._save_speed()

    def _update_speed_label(self):
        if self._speed_label is not None:
            run_on_ui_thread(lambda: self._speed_label.setText(str(self._speed)))

    def _on_close_click(self):
        self._active = False
        self._stop_scroll()
        self._stop_watcher()
        self._remove_overlay()

    def _update_play_button(self):
        if self._btn_play is None:
            return
        if self._scrolling:
            self._btn_play.setText("⏸")
        else:
            self._btn_play.setText("▶")

    def _start_scroll(self):
        self._cancel_runnable()
        if not self._scrolling or self._touch_held:
            return

        auto_nav = bool(self.get_setting("auto_navigate", False))
        nav_delay_ticks = self._get_nav_delay_ticks()

        def do_scroll():
            if not self._scrolling or self._chat_list_view is None:
                return
            can_scroll = True
            try:
                can_scroll = self._chat_list_view.canScrollVertically(self._direction)
            except Exception:
                pass
            if can_scroll:
                self._end_reached_count = 0
                try:
                    pixels = self._speed * 3 * self._direction
                    self._chat_list_view.smoothScrollBy(0, pixels, None)
                except Exception:
                    try:
                        pixels = self._speed * 3 * self._direction
                        self._chat_list_view.smoothScrollBy(0, pixels)
                    except Exception:
                        self._scrolling = False
                        run_on_ui_thread(lambda: self._update_play_button())
                        return
            else:
                self._end_reached_count += 1
                if auto_nav and self._end_reached_count > nav_delay_ticks:
                    self._end_reached_count = 0
                    run_on_ui_thread(lambda: self._navigate_to_next())
                    return
                if not auto_nav and self._end_reached_count > BOTTOM_PAUSE_TICKS:
                    self._end_reached_count = 0
                    self._scrolling = False
                    run_on_ui_thread(lambda: self._update_play_button())
                    return
            if self._scrolling and self._runnable is not None:
                AndroidUtilities.runOnUIThread(self._runnable, SCROLL_INTERVAL)

        r = R(do_scroll)
        self._runnable = r
        AndroidUtilities.runOnUIThread(r, SCROLL_INTERVAL)

    def _navigate_to_next(self):
        fragment = self._fragment
        if fragment is None:
            return
        try:
            current_chat = get_private_field(fragment, "currentChat")
            if current_chat is None:
                self._scrolling = False
                self._update_play_button()
                return
            is_channel = ChatObject.isChannel(current_chat)
            is_forum = False
            try:
                is_forum = bool(current_chat.forum)
            except Exception:
                pass
            if not is_channel and not is_forum:
                self._end_reached_count = 0
                self._scrolling = False
                self._update_play_button()
                return

            current_dialog_id = get_private_field(fragment, "dialog_id")
            account = fragment.getCurrentAccount()
            controller = MessagesController.getInstance(account)
            dialogs = controller.getAllDialogs() if hasattr(controller, "getAllDialogs") else controller.allDialogs

            next_id = self._find_next_unread(dialogs, current_dialog_id, controller)
            if next_id is None:
                self._end_reached_count = 0
                self._scrolling = False
                self._update_play_button()
                return

            self._cancel_runnable()
            self._detach_touch_listener()
            self._remove_overlay_view()

            args = Bundle()
            if next_id < 0:
                args.putLong("chat_id", -next_id)
            else:
                args.putLong("user_id", next_id)
            new_frag = ChatActivity(args)
            fragment.presentFragment(new_frag, True)

            self._last_fragment_id = _JavaSystem.identityHashCode(new_frag)

            def reattach():
                if not self._active:
                    return
                self._show_overlay(new_frag, auto_start=True)

            run_on_ui_thread(reattach, 500)
        except Exception as e:
            self.log(f"AutoScroll navigate error: {e}")

    def _find_next_unread(self, dialogs, current_dialog_id, controller):
        found = False
        for i in range(dialogs.size()):
            d = dialogs.get(i)
            if d.id == current_dialog_id:
                found = True
                continue
            if found and d.unread_count > 0 and d.id < 0:
                chat = controller.getChat(jlong(-d.id))
                if chat is not None:
                    is_ch = ChatObject.isChannel(chat)
                    is_f = False
                    try:
                        is_f = bool(chat.forum)
                    except Exception:
                        pass
                    if is_ch or is_f:
                        return d.id
        for i in range(dialogs.size()):
            d = dialogs.get(i)
            if d.id == current_dialog_id:
                return None
            if d.unread_count > 0 and d.id < 0:
                chat = controller.getChat(jlong(-d.id))
                if chat is not None:
                    is_ch = ChatObject.isChannel(chat)
                    is_f = False
                    try:
                        is_f = bool(chat.forum)
                    except Exception:
                        pass
                    if is_ch or is_f:
                        return d.id
        return None

    def _stop_scroll(self):
        self._scrolling = False
        self._cancel_runnable()
        if self._btn_play is not None:
            self._update_play_button()

    def _cancel_runnable(self):
        if self._runnable is not None:
            try:
                AndroidUtilities.cancelRunOnUIThread(self._runnable)
            except Exception:
                pass
            self._runnable = None

    def _remove_overlay(self):
        self._detach_touch_listener()
        self._remove_overlay_view()
        self._fragment = None

    def _remove_overlay_view(self):
        if self._overlay is not None:
            try:
                parent = self._overlay.getParent()
                if parent is not None:
                    parent.removeView(self._overlay)
            except Exception:
                pass
            self._overlay = None
            self._overlay_parent = None
            self._panel = None
            self._btn_play = None
            self._btn_up = None
            self._btn_down = None
            self._speed_label = None
            self._chat_list_view = None

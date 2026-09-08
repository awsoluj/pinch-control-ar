import math
import time
import os
import platform
import threading
import cv2
import numpy as np

if platform.system() == 'Windows':
    import ctypes
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

from panda3d.core import Texture as PandaTexture, Point3
from ursina import Ursina, Entity, camera, Texture, color, window, Button, Text, destroy
from ursina.prefabs.input_field import InputField

from hand_tracker import HandTracker

try:
    import mss
    MSS_AVAILABLE = True
except ImportError:
    MSS_AVAILABLE = False

try:
    import win32gui
    import win32ui
    PYWIN32_AVAILABLE = True
except ImportError:
    PYWIN32_AVAILABLE = False

try:
    import tkinter as tk
    from tkinter import filedialog
    TKINTER_AVAILABLE = True
except ImportError:
    TKINTER_AVAILABLE = False

BROWSER_WINDOW_CLASSES = ('Chrome_WidgetWin_1',)


SCREEN_START_DEPTH = 12.0
SCREEN_SPACING = 3.0
SCALE_LIMITS = (0.3, 4.0)
DRAG_LERP = 0.35
DEFAULT_SCREEN_WIDTH = 2.2

UI_PANEL_LEFT = -0.38
UI_PANEL_RIGHT = 0.30
UI_ROW_HEIGHT = 0.05
UI_ROW_GAP = 0.02
UI_LABEL1_Y = 0.475
UI_INPUT_ROW_Y = 0.415
UI_LABEL2_Y = 0.35
UI_SHARE_ROW_Y = 0.29
UI_URL_DISPLAY_MAX_CHARS = 36
UI_ADD_BUTTON_WIDTH = 0.13
UI_BROWSE_BUTTON_WIDTH = 0.10
UI_SHARE_BUTTON_WIDTH = (UI_PANEL_RIGHT - UI_PANEL_LEFT - UI_ROW_GAP) / 2

UI_LABEL_COLOR = color.rgba(0.72, 0.78, 0.9, 1.0)
UI_ADD_COLOR = color.azure
UI_SCREEN_SHARE_COLOR = color.turquoise
UI_BROWSER_SHARE_COLOR = color.violet

VIDEO_SOURCES = []

class VideoTexturePlayer:

    def __init__(self, source):
        self.source = source
        self.cap = None
        self.frame_interval = 1.0 / 30.0
        self._last_read_time = 0.0
        self.opened = False
        self.aspect_ratio = 16 / 9
        self.title = os.path.basename(source)

        if not os.path.isfile(source):
            print(f"[pinch-control-ar] Video file not found: {source} -- screen will use a flat color instead.")
            return

        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            print(f"[pinch-control-ar] Could not open video source: {source} -- screen will use a flat color instead.")
            return

        self.cap = cap
        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps and fps > 1:
            self.frame_interval = 1.0 / fps
        self.opened = True
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if height:
            self.aspect_ratio = width / height
        print(f"[pinch-control-ar] Video opened: {source} ({width}x{height} @ {fps:.1f}fps)")

    def get_next_frame(self):
        if not self.opened:
            return None
        now = time.time()
        if now - self._last_read_time < self.frame_interval:
            return None
        self._last_read_time = now

        ok, frame = self.cap.read()
        if not ok:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self.cap.read()
        if ok:
            return frame
        return None

    def stop(self):
        if self.cap is not None:
            self.cap.release()
        self.opened = False

def _display_label(source, max_len=48):
    if source.lower().startswith(('http://', 'https://')):
        label = source
    else:
        normalized = source.replace('\\', '/').rstrip('/')
        label = os.path.basename(normalized) or source
    if len(label) > max_len:
        label = label[:max_len - 1] + '…'
    return label

def _find_browser_windows():
    if not PYWIN32_AVAILABLE:
        return []
    results = []

    def _enum_handler(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd):
            return
        if win32gui.GetClassName(hwnd) not in BROWSER_WINDOW_CLASSES:
            return
        title = win32gui.GetWindowText(hwnd)
        if not title:
            return
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        if (right - left) > 50 and (bottom - top) > 50:
            results.append((hwnd, title))

    win32gui.EnumWindows(_enum_handler, None)
    return results

class LiveCapturePlayer:

    MODE_SCREEN = 'screen'
    MODE_WINDOW = 'window'

    def __init__(self, mode, hwnd=None, monitor_index=1, title=''):
        self.mode = mode
        self.hwnd = hwnd
        self.title = title
        self.opened = False
        self.aspect_ratio = 16 / 9
        self.frame_interval = 1.0 / 30.0
        self._last_read_time = 0.0
        self._sct = None
        self._monitor = None

        if mode == self.MODE_SCREEN:
            if not MSS_AVAILABLE:
                print("[pinch-control-ar] 'mss' not installed -- screen capture disabled (pip install mss).")
                return
            self._sct = mss.mss()
            self._monitor = self._sct.monitors[monitor_index]
            self.aspect_ratio = self._monitor['width'] / self._monitor['height']
            self.title = f"Screen {monitor_index}"
            self.opened = True
            print(f"[pinch-control-ar] Screen capture started ({self._monitor['width']}x{self._monitor['height']}).")
        elif mode == self.MODE_WINDOW:
            if not PYWIN32_AVAILABLE:
                print("[pinch-control-ar] 'pywin32' not installed -- window capture disabled (pip install pywin32).")
                return
            if not hwnd or not win32gui.IsWindow(hwnd):
                print("[pinch-control-ar] Browser window is no longer available.")
                return
            self.opened = True
            print(f"[pinch-control-ar] Capturing browser window: {title}")

    def get_next_frame(self):
        if not self.opened:
            return None
        now = time.time()
        if now - self._last_read_time < self.frame_interval:
            return None
        self._last_read_time = now
        if self.mode == self.MODE_SCREEN:
            return self._capture_screen()
        return self._capture_window()

    def _capture_screen(self):
        try:
            shot = self._sct.grab(self._monitor)
            return np.array(shot)[:, :, :3]
        except Exception:
            return None

    def _capture_window(self):
        if not win32gui.IsWindow(self.hwnd):
            self.opened = False
            return None
        if win32gui.IsIconic(self.hwnd):
            return None
        try:
            left, top, right, bottom = win32gui.GetWindowRect(self.hwnd)
            w, h = right - left, bottom - top
            if w <= 0 or h <= 0:
                return None

            hwnd_dc = win32gui.GetWindowDC(self.hwnd)
            mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
            save_dc = mfc_dc.CreateCompatibleDC()
            save_bitmap = win32ui.CreateBitmap()
            save_bitmap.CreateCompatibleBitmap(mfc_dc, w, h)
            save_dc.SelectObject(save_bitmap)

            rendered = ctypes.windll.user32.PrintWindow(self.hwnd, save_dc.GetSafeHdc(), 2)

            bmp_info = save_bitmap.GetInfo()
            bmp_bits = save_bitmap.GetBitmapBits(True)
            img = np.frombuffer(bmp_bits, dtype=np.uint8).reshape(
                (bmp_info['bmHeight'], bmp_info['bmWidth'], 4)
            )
            frame = np.ascontiguousarray(img[:, :, :3])

            win32gui.DeleteObject(save_bitmap.GetHandle())
            save_dc.DeleteDC()
            mfc_dc.DeleteDC()
            win32gui.ReleaseDC(self.hwnd, hwnd_dc)

            if not rendered:
                return None
            if h:
                self.aspect_ratio = w / h
            return frame
        except Exception:
            return None

    def stop(self):
        if self._sct is not None:
            try:
                self._sct.close()
            except Exception:
                pass
        self.opened = False

class VirtualScreen:

    def __init__(self, video_source, start_position, name="", on_close=None):
        self.name = name
        self.start_position = start_position
        self.base_scale = (DEFAULT_SCREEN_WIDTH, DEFAULT_SCREEN_WIDTH * 0.6)
        self.on_close = on_close

        if isinstance(video_source, (VideoTexturePlayer, LiveCapturePlayer)):
            self.video_player = video_source
        else:
            self.video_player = VideoTexturePlayer(video_source)
        if self.video_player.opened:
            self.base_scale = (DEFAULT_SCREEN_WIDTH, DEFAULT_SCREEN_WIDTH / self.video_player.aspect_ratio)
            screen_color = color.white
        else:
            screen_color = color.azure

        self.entity = Entity(
            model='quad',
            color=screen_color,
            scale=self.base_scale,
            position=start_position,
            collider='box',
        )
        self.texture = None
        self.normal_color = screen_color
        self.locked = False

        self.close_button = Button(
            parent=self.entity,
            text='X',
            color=color.red,
            scale=(0.07, 0.07),
            position=(0.44, 0.44, -0.01),
        )
        self.close_button.on_click = self._request_close

        self.grabbed_by = None
        self.grab_offset = (0, 0, 0)
        self.grab_depth = 0.0

        self.two_hand_active = False
        self.two_hand_labels = None
        self.two_hand_initial_dist = None
        self.two_hand_initial_angle_z = None
        self.two_hand_initial_angle_y = None
        self.two_hand_base_scale = None
        self.two_hand_base_rotation_z = None
        self.two_hand_base_rotation_y = None

    def _request_close(self):
        if self.on_close is not None:
            self.on_close(self)

    def stop(self):
        if hasattr(self.video_player, 'stop'):
            self.video_player.stop()

    def update_video(self):
        if not self.video_player.opened:
            return
        frame = self.video_player.get_next_frame()
        if frame is not None:
            self._update_texture(frame)

    def _ensure_texture(self, frame_shape):
        h, w = frame_shape[:2]
        ptex = PandaTexture(f'video_{self.name}')
        ptex.setup2dTexture(w, h, PandaTexture.T_unsigned_byte, PandaTexture.F_rgb)
        self.texture = Texture(ptex)
        self.entity.texture = self.texture

    def _update_texture(self, frame_bgr):
        if self.texture is None:
            self._ensure_texture(frame_bgr.shape)
        bgr = np.flipud(frame_bgr)
        bgr = np.ascontiguousarray(bgr)
        self.texture._texture.set_ram_image_as(bgr.tobytes(), "BGR")

    def toggle_lock(self, locked):
        self.locked = locked
        if locked:
            self.grabbed_by = None
            self.two_hand_active = False
            self.two_hand_labels = None
            self.entity.color = color.gray
        else:
            self.entity.color = self.normal_color

    def reset(self):
        self.entity.position = self.start_position
        self.entity.scale = self.base_scale
        self.entity.rotation_x = 0
        self.entity.rotation_y = 0
        self.entity.rotation_z = 0
        self.grabbed_by = None
        self.two_hand_active = False
        self.two_hand_labels = None

class ARInterface:
    def __init__(self):
        self.app = Ursina()
        window.title = 'Pinch Control AR'
        window.borderless = False

        self.tracker = HandTracker(camera_index=0)
        self.tracker.start()

        self._last_frame_obj = None
        self._bg_texture = None
        self._locked = False

        bg_depth = 40
        half_w = bg_depth * math.tan(math.radians(camera.fov) / 2.0)
        half_h = half_w / window.aspect_ratio
        self.background = Entity(
            model='quad',
            parent=camera,
            position=(0, 0, bg_depth),
            scale=(half_w * 2, half_h * 2),
        )

        self.screens = []
        for i, source in enumerate(VIDEO_SOURCES):
            start_pos = self._grid_position(i)
            screen = VirtualScreen(source, start_pos, name=f"screen_{i}", on_close=self._remove_screen)
            self.screens.append(screen)

        self._cursor_entities = [
            Entity(model='sphere', scale=0.25, color=color.white, visible=False)
            for _ in range(2)
        ]

        self._pending_screens = []
        self._pending_lock = threading.Lock()

        Text(
            text='ADD VIDEO',
            parent=camera.ui,
            position=(UI_PANEL_LEFT + 0.015, UI_LABEL1_Y),
            scale=0.75,
            color=UI_LABEL_COLOR,
            background=True,
        )
        input_width = UI_PANEL_RIGHT - UI_PANEL_LEFT - 2 * UI_ROW_GAP - UI_BROWSE_BUTTON_WIDTH - UI_ADD_BUTTON_WIDTH
        self.url_input = InputField(
            parent=camera.ui,
            position=(UI_PANEL_LEFT + input_width / 2, UI_INPUT_ROW_Y),
            scale_x=input_width,
            scale_y=UI_ROW_HEIGHT,
            character_limit=300,
            submit_on=['enter'],
        )
        self.url_input.text_field.scale *= 0.55
        self.url_input.on_submit = self._on_add_video_submit

        def _render_url_input():
            if self.url_input.limit_content_to:
                org_length = len(self.url_input.text_field.text)
                self.url_input.text_field.text = ''.join(
                    e for e in self.url_input.text_field.text if e in self.url_input.limit_content_to
                )
                self.url_input.text_field.cursor.x -= org_length - len(self.url_input.text_field.text)
                self.url_input.text_field.cursor.x = max(0, self.url_input.text_field.cursor.x)

            if self.url_input.hide_content:
                replacement_char = '*' if self.url_input.hide_content is True else self.url_input.hide_content
                self.url_input.text_field.text_entity.text = replacement_char * len(self.url_input.text_field.text)
                return

            full_text = self.url_input.text_field.text
            display_text = full_text
            if len(display_text) > UI_URL_DISPLAY_MAX_CHARS:
                display_text = '…' + display_text[-(UI_URL_DISPLAY_MAX_CHARS - 1):]
            self.url_input.text_field.text_entity.text = display_text

        self.url_input.text_field.render = _render_url_input
        self.url_input.text_field.render()

        self.browse_button = Button(
            text='Browse',
            parent=camera.ui,
            position=(UI_PANEL_LEFT + input_width + UI_ROW_GAP + UI_BROWSE_BUTTON_WIDTH / 2, UI_INPUT_ROW_Y),
            scale=(UI_BROWSE_BUTTON_WIDTH, UI_ROW_HEIGHT),
            color=color.gray,
            highlight_scale=1.05,
        )
        self.browse_button.on_click = self._on_browse_video

        self.add_button = Button(
            text='Add',
            parent=camera.ui,
            position=(UI_PANEL_LEFT + input_width + UI_ROW_GAP + UI_BROWSE_BUTTON_WIDTH + UI_ROW_GAP + UI_ADD_BUTTON_WIDTH / 2, UI_INPUT_ROW_Y),
            scale=(UI_ADD_BUTTON_WIDTH, UI_ROW_HEIGHT),
            color=UI_ADD_COLOR,
            highlight_scale=1.05,
        )
        self.add_button.on_click = self._on_add_video_submit

        Text(
            text='LIVE SOURCE SHARING',
            parent=camera.ui,
            position=(UI_PANEL_LEFT + 0.015, UI_LABEL2_Y),
            scale=0.75,
            color=UI_LABEL_COLOR,
            background=True,
        )

        self.share_screen_button = Button(
            text='🖥  Share Screen',
            parent=camera.ui,
            position=(UI_PANEL_LEFT + UI_SHARE_BUTTON_WIDTH / 2, UI_SHARE_ROW_Y),
            scale=(UI_SHARE_BUTTON_WIDTH, UI_ROW_HEIGHT),
            color=UI_SCREEN_SHARE_COLOR,
            highlight_scale=1.05,
        )
        self.share_screen_button.on_click = self._on_share_screen

        self.share_browser_button = Button(
            text='Share Browser',
            parent=camera.ui,
            position=(UI_PANEL_LEFT + UI_SHARE_BUTTON_WIDTH + UI_ROW_GAP + UI_SHARE_BUTTON_WIDTH / 2, UI_SHARE_ROW_Y),
            scale=(UI_SHARE_BUTTON_WIDTH, UI_ROW_HEIGHT),
            color=UI_BROWSER_SHARE_COLOR,
            highlight_scale=1.05,
        )
        self.share_browser_button.on_click = self._on_share_browser

    def _set_status(self, text, level='info'):
        print(f"[pinch-control-ar] {text}")

    def _on_browse_video(self):
        if not TKINTER_AVAILABLE:
            self._set_status('File browser not available (tkinter missing).', 'warning')
            return
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        path = filedialog.askopenfilename(
            title='Select a video file',
            filetypes=[
                ('Video files', '*.mp4 *.mkv *.avi *.mov *.webm *.m4v *.wmv'),
                ('All files', '*.*'),
            ],
        )
        root.destroy()
        if path:
            self.url_input.text_field.text = path
            self.url_input.text_field.render()

    def _on_add_video_submit(self):
        source = self.url_input.text_field.text.strip()
        if not source:
            return
        self.url_input.text_field.text = ''
        self.url_input.text_field.render()
        self._set_status(f'Loading: {_display_label(source)}', 'info')
        threading.Thread(target=self._load_video_worker, args=(source,), daemon=True).start()

    def _load_video_worker(self, source):
        player = VideoTexturePlayer(source)
        with self._pending_lock:
            self._pending_screens.append((source, player))

    def _on_share_screen(self):
        player = LiveCapturePlayer(mode=LiveCapturePlayer.MODE_SCREEN, monitor_index=1)
        with self._pending_lock:
            self._pending_screens.append((player.title or 'Screen share', player))

    def _on_share_browser(self):
        if not PYWIN32_AVAILABLE:
            self._set_status("'pywin32' not installed -- run: pip install pywin32", 'warning')
            return
        windows = _find_browser_windows()
        if not windows:
            self._set_status('No supported browser window found (Chrome/Edge/Opera/OperaGX).', 'warning')
            return
        foreground = win32gui.GetForegroundWindow()
        chosen = next((w for w in windows if w[0] == foreground), windows[0])
        hwnd, title = chosen
        player = LiveCapturePlayer(mode=LiveCapturePlayer.MODE_WINDOW, hwnd=hwnd, title=title)
        with self._pending_lock:
            self._pending_screens.append((title, player))

    def _grid_position(self, index):
        half_view_w = SCREEN_START_DEPTH * math.tan(math.radians(camera.fov) / 2.0)
        columns_per_row = max(1, int((2 * half_view_w) // SCREEN_SPACING))
        row = index // columns_per_row
        col = index % columns_per_row
        offset_x = (col - (columns_per_row - 1) / 2.0) * SCREEN_SPACING
        offset_y = -row * (DEFAULT_SCREEN_WIDTH * 0.6 + 1.0)
        return (
            camera.world_position
            + camera.forward * SCREEN_START_DEPTH
            + camera.right * offset_x
            + camera.up * offset_y
        )

    def _remove_screen(self, screen):
        screen.stop()
        destroy(screen.entity)
        if screen in self.screens:
            self.screens.remove(screen)
        print(f"[pinch-control-ar] Closed {screen.name}.")

    def _drain_pending_screens(self):
        with self._pending_lock:
            ready = self._pending_screens
            self._pending_screens = []
        for source, player in ready:
            index = len(self.screens)
            start_pos = self._grid_position(index)
            screen = VirtualScreen(player, start_pos, name=f"screen_{index}", on_close=self._remove_screen)
            self.screens.append(screen)
            status = 'added' if player.opened else 'added (video could not be opened, using flat color)'
            self._set_status(f'{_display_label(source)} {status}', 'success' if player.opened else 'warning')
            print(f"[pinch-control-ar] Added new screen for: {source}")

            half_view_w = SCREEN_START_DEPTH * math.tan(math.radians(camera.fov) / 2.0)
            half_view_h = half_view_w / window.aspect_ratio
            offset_y = (start_pos - camera.world_position).dot(camera.up)
            half_screen_h = screen.entity.scale_y / 2.0
            if abs(offset_y) + half_screen_h > half_view_h:
                print(f"[pinch-control-ar] WARNING: {screen.name} may be outside the camera's "
                      f"vertical view (too many rows).")

    def _ensure_bg_texture(self, frame_shape):
        h, w = frame_shape[:2]
        ptex = PandaTexture('webcam_feed')
        ptex.setup2dTexture(w, h, PandaTexture.T_unsigned_byte, PandaTexture.F_rgb)
        self._bg_texture = Texture(ptex)
        self.background.texture = self._bg_texture

    def _update_bg_texture(self, frame_bgr):
        if self._bg_texture is None:
            self._ensure_bg_texture(frame_bgr.shape)
        bgr = np.flipud(frame_bgr)
        bgr = np.ascontiguousarray(bgr)
        self._bg_texture._texture.set_ram_image_as(bgr.tobytes(), "BGR")

    def _unproject(self, u, v, depth):
        ndc_x = (u - 0.5) * 2.0
        ndc_y = (0.5 - v) * 2.0

        fov_x_rad = math.radians(camera.fov)
        half_w = depth * math.tan(fov_x_rad / 2.0)
        half_h = half_w / window.aspect_ratio

        return (
            camera.world_position
            + camera.forward * depth
            + camera.right * (ndc_x * half_w)
            + camera.up * (ndc_y * half_h)
        )

    def _ray_plane_hit(self, u, v, screen):
        ndc_x = (u - 0.5) * 2.0
        ndc_y = (0.5 - v) * 2.0
        fov_x_rad = math.radians(camera.fov)
        tan_half = math.tan(fov_x_rad / 2.0)
        direction = (
            camera.forward
            + camera.right * (ndc_x * tan_half)
            + camera.up * (ndc_y * tan_half / window.aspect_ratio)
        )
        denom = direction.dot(screen.entity.forward)
        if abs(denom) < 1e-6:
            return None
        t = (screen.entity.world_position - camera.world_position).dot(screen.entity.forward) / denom
        if t <= 0:
            return None
        return camera.world_position + direction * t

    def _point_in_screen_bounds(self, u, v, screen):
        point = self._ray_plane_hit(u, v, screen)
        if point is None:
            return False, None, None
        local = screen.entity.get_relative_point(render, Point3(point.x, point.y, point.z))
        inside = abs(local.x) <= 0.5 and abs(local.y) <= 0.5
        return inside, local.x, local.y

    def _screen_containing_uv(self, u, v):
        for s in self.screens:
            inside, _, _ = self._point_in_screen_bounds(u, v, s)
            if inside:
                return s
        return None

    def _two_hand_metrics(self, hand_a, hand_b, ref_depth):
        ua, va, da = hand_a
        ub, vb, db = hand_b

        p_a_fixed = self._unproject(ua, va, ref_depth)
        p_b_fixed = self._unproject(ub, vb, ref_depth)
        diff_fixed = p_b_fixed - p_a_fixed
        dist = max(diff_fixed.length(), 1e-4)
        angle_z = math.atan2(diff_fixed.dot(camera.up), diff_fixed.dot(camera.right))

        p_a_real = self._unproject(ua, va, da)
        p_b_real = self._unproject(ub, vb, db)
        diff_real = p_b_real - p_a_real
        angle_y = math.atan2(diff_real.dot(camera.forward), diff_real.dot(camera.right))

        return dist, angle_z, angle_y

    def _start_two_hand(self, screen, hand_a, hand_b, label_a, label_b):
        ref_depth = (screen.entity.world_position - camera.world_position).dot(camera.forward)
        dist, angle_z, angle_y = self._two_hand_metrics(hand_a, hand_b, ref_depth)

        screen.two_hand_active = True
        screen.two_hand_labels = (label_a, label_b)
        screen.two_hand_ref_depth = ref_depth
        screen.two_hand_initial_dist = dist
        screen.two_hand_initial_angle_z = angle_z
        screen.two_hand_initial_angle_y = angle_y
        screen.two_hand_base_scale = (screen.entity.scale_x, screen.entity.scale_y)
        screen.two_hand_base_rotation_z = screen.entity.rotation_z
        screen.two_hand_base_rotation_y = screen.entity.rotation_y
        screen.grabbed_by = None

    def _update_two_hand(self, screen, dist, angle_z, angle_y):
        raw_ratio = dist / screen.two_hand_initial_dist
        scale_factor = max(SCALE_LIMITS[0], min(raw_ratio, SCALE_LIMITS[1]))
        screen.entity.scale_x = screen.two_hand_base_scale[0] * scale_factor
        screen.entity.scale_y = screen.two_hand_base_scale[1] * scale_factor

        angle_z_delta_deg = -math.degrees(angle_z - screen.two_hand_initial_angle_z)
        screen.entity.rotation_z = screen.two_hand_base_rotation_z + angle_z_delta_deg

        angle_y_delta_deg = math.degrees(angle_y - screen.two_hand_initial_angle_y)
        screen.entity.rotation_y = screen.two_hand_base_rotation_y + angle_y_delta_deg

    def _continue_active_two_hand(self, hand_points):
        for screen in self.screens:
            if not screen.two_hand_active:
                continue
            label_a, label_b = screen.two_hand_labels
            if label_a not in hand_points or label_b not in hand_points:
                continue
            dist, angle_z, angle_y = self._two_hand_metrics(
                hand_points[label_a], hand_points[label_b], screen.two_hand_ref_depth
            )
            self._update_two_hand(screen, dist, angle_z, angle_y)

    def _end_two_hand_for_pair_if_needed(self, pinching_hands, world_points, hand_points):
        for screen in self.screens:
            if not screen.two_hand_active:
                continue
            label_a, label_b = screen.two_hand_labels
            if label_a in pinching_hands and label_b in pinching_hands:
                continue

            screen.two_hand_active = False
            remaining = [l for l in (label_a, label_b) if l in pinching_hands]
            if len(remaining) == 1 and remaining[0] in hand_points:
                label = remaining[0]
                u, v, _ = hand_points[label]
                screen.grabbed_by = label
                screen.grab_depth = (screen.entity.world_position - camera.world_position).dot(camera.forward)
                world_pinch_locked = self._unproject(u, v, screen.grab_depth)
                screen.grab_offset = screen.entity.world_position - world_pinch_locked
            screen.two_hand_labels = None

    def _continue_single_hand_drags(self, hands, is_new_frame):
        for screen in self.screens:
            label = screen.grabbed_by
            if label is None:
                continue
            if label not in hands:
                print(f"[pinch-control-ar] Grabbing hand ({label}) lost entirely on {screen.name} -- releasing.")
                screen.grabbed_by = None
                continue

            state = hands[label]
            if state.is_pinching and state.pinch_point is not None:
                u, v, _ = state.pinch_point
                world_pinch_locked = self._unproject(u, v, screen.grab_depth)
                target = world_pinch_locked + screen.grab_offset
                current = screen.entity.world_position
                new_pos = current + (target - current) * DRAG_LERP
                screen.entity.world_position = new_pos
            if is_new_frame and state.pinch_just_ended:
                print(f"[pinch-control-ar] Released {screen.name}.")
                screen.grabbed_by = None

    def _handle_fresh_pinch(self, label, state, world_points, hand_points):
        if state.pinch_point is None or label not in world_points:
            return
        u, v, _ = state.pinch_point
        screen_at_point = self._screen_containing_uv(u, v)

        other_label, active_screen = None, None
        for s in self.screens:
            if s.grabbed_by is not None and s.grabbed_by != label:
                active_screen, other_label = s, s.grabbed_by
                break

        if active_screen is not None and (screen_at_point is None or screen_at_point is active_screen):
            self._start_two_hand(active_screen, hand_points[other_label], hand_points[label], other_label, label)
            print(f"[pinch-control-ar] Upgraded to two-hand on {active_screen.name} ({other_label} + {label}).")
            return

        if screen_at_point is None:
            return
        if screen_at_point.locked or screen_at_point.grabbed_by is not None or screen_at_point.two_hand_active:
            return

        screen_at_point.grabbed_by = label
        screen_at_point.grab_depth = (screen_at_point.entity.world_position - camera.world_position).dot(camera.forward)
        world_pinch_locked = self._unproject(u, v, screen_at_point.grab_depth)
        screen_at_point.grab_offset = screen_at_point.entity.world_position - world_pinch_locked
        print(f"[pinch-control-ar] Grabbed {screen_at_point.name} with {label} hand (inside bounds).")

    def update(self):
        self._drain_pending_screens()

        frame, hands = self.tracker.get_latest()
        if frame is None:
            return

        is_new_frame = frame is not self._last_frame_obj
        if is_new_frame:
            self._update_bg_texture(frame)
            self._last_frame_obj = frame

        for screen in self.screens:
            screen.update_video()

        world_points = {}
        hand_points = {}
        for label, state in hands.items():
            if state.detected and state.pinch_point is not None:
                u, v, est_depth = state.pinch_point
                depth = max(2.0, min(est_depth, 20.0))
                hand_points[label] = (u, v, depth)
                world_points[label] = self._unproject(u, v, depth)

        pinching_hands = [label for label, state in hands.items()
                          if state.is_pinching and label in world_points]

        if not self._locked:
            self._continue_active_two_hand(hand_points)
            self._end_two_hand_for_pair_if_needed(pinching_hands, world_points, hand_points)
            self._continue_single_hand_drags(hands, is_new_frame)
            if is_new_frame:
                for label, state in hands.items():
                    if state.pinch_just_started:
                        self._handle_fresh_pinch(label, state, world_points, hand_points)

        self._update_cursors(hands, world_points)

    def _update_cursors(self, hands, world_points):
        active_labels = list(world_points.keys())
        for i, cursor in enumerate(self._cursor_entities):
            if i >= len(active_labels):
                cursor.visible = False
                continue
            label = active_labels[i]
            pos = world_points[label]
            cursor.position = pos
            cursor.visible = False

            if self._locked:
                cursor.color = color.gray
                continue

            state = hands.get(label)
            u, v = (state.pinch_point[0], state.pinch_point[1]) if state and state.pinch_point else (None, None)

            is_manipulating = any(
                (s.grabbed_by == label) or (s.two_hand_active and label in (s.two_hand_labels or ()))
                for s in self.screens
            )
            inside_some_screen = False
            if u is not None:
                inside_some_screen = any(
                    self._point_in_screen_bounds(u, v, s)[0] for s in self.screens if not s.locked
                )
            if is_manipulating:
                cursor.color = color.lime
            elif inside_some_screen:
                cursor.color = color.yellow
            else:
                cursor.color = color.white

    def toggle_lock(self):
        self._locked = not self._locked
        for screen in self.screens:
            screen.toggle_lock(self._locked)
        print(f"[pinch-control-ar] All screens {'LOCKED' if self._locked else 'unlocked'}.")

    def reset_screens(self):
        for screen in self.screens:
            screen.reset()
        print("[pinch-control-ar] All screens reset to default position/scale/rotation.")

    def run(self):
        self.app.run()

    def shutdown(self):
        self.tracker.stop()
        for screen in self.screens:
            screen.stop()

if __name__ == '__main__':
    iface = ARInterface()

    def update():
        iface.update()

    def input(key):
        if iface.url_input.active:
            return
        if key == 'r':
            iface.reset_screens()
        elif key == 'l':
            iface.toggle_lock()

    print("[pinch-control-ar] Press R to reset all screens, L to lock/unlock all of them.")

    try:
        iface.run()
    finally:
        iface.shutdown()
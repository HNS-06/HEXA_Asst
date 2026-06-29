"""
HEXA OS - Vision Engine
===========================
Screen understanding, OCR, object detection, and visual analysis.
Captures screenshots, recognizes UI elements, reads text from screen,
and understands visual context.
"""

import asyncio
import io
import time
from pathlib import Path
from typing import Optional, Any
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class VisionMode(Enum):
    PASSIVE = "passive"      # Periodic screenshots for context
    ACTIVE = "active"        # On-demand analysis
    TRACKING = "tracking"    # Track specific UI elements
    OCR = "ocr"              # Text extraction focus


@dataclass
class ScreenRegion:
    """A rectangular region on screen."""
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0

    @property
    def area(self) -> int:
        return self.width * self.height

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + self.width // 2, self.y + self.height // 2)

    def contains(self, point: tuple[int, int]) -> bool:
        return (self.x <= point[0] <= self.x + self.width and
                self.y <= point[1] <= self.y + self.height)


@dataclass
class DetectedText:
    """Text detected via OCR."""
    content: str
    confidence: float
    region: ScreenRegion
    language: str = "en"


@dataclass
class DetectedObject:
    """Object detected via YOLO or similar."""
    label: str
    confidence: float
    region: ScreenRegion
    class_id: int = 0


@dataclass
class UIElement:
    """A recognized UI element."""
    element_type: str  # button, textbox, menu, icon, text, window
    label: str
    region: ScreenRegion
    interactive: bool = False
    properties: dict = field(default_factory=dict)


@dataclass
class ScreenAnalysis:
    """Complete analysis of a screen capture."""
    timestamp: datetime = field(default_factory=datetime.now)
    screenshot_path: Optional[str] = None
    active_window: str = ""
    detected_text: list[DetectedText] = field(default_factory=list)
    detected_objects: list[DetectedObject] = field(default_factory=list)
    ui_elements: list[UIElement] = field(default_factory=list)
    summary: str = ""
    resolution: tuple[int, int] = (0, 0)


class VisionEngine:
    """Provides visual understanding of the desktop environment.

    Capabilities:
    - Screenshot capture and analysis
    - OCR (text extraction from screen)
    - UI element recognition
    - Object detection (YOLO)
    - Screen region monitoring
    - Visual context understanding
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._ocr_engine = None
        self._yolo_model = None
        self._capture_interval_ms = 2000
        self._last_capture: Optional[ScreenAnalysis] = None
        self._monitoring = False
        self._initialized = False
        self._screenshot_dir = Path("Logs/screenshots")
        self._screenshot_dir.mkdir(parents=True, exist_ok=True)

    async def initialize(self) -> None:
        """Initialize vision components."""
        if self._initialized:
            return

        if self.config:
            self._capture_interval_ms = self.config.vision.screenshot_interval_ms

        await self._init_ocr()
        await self._init_yolo()
        self._initialized = True
        logger.info("Vision Engine initialized")

    async def _init_ocr(self) -> None:
        """Initialize OCR engine."""
        if self.config and self.config.vision.ocr_engine == "paddleocr":
            try:
                from paddleocr import PaddleOCR
                self._ocr_engine = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
                logger.info("PaddleOCR loaded")
                return
            except ImportError:
                logger.warning("PaddleOCR not available")

        try:
            import pytesseract
            self._ocr_engine = "tesseract"
            logger.info("Tesseract OCR available")
        except ImportError:
            logger.warning("No OCR engine available")

    async def _init_yolo(self) -> None:
        """Initialize YOLO object detection."""
        try:
            from ultralytics import YOLO
            model_name = self.config.vision.yolo_model if self.config else "yolov8n"
            self._yolo_model = YOLO(f"{model_name}.pt")
            logger.info(f"YOLO model loaded: {model_name}")
        except Exception as e:
            logger.warning(f"YOLO not available: {e}")

    # â”€â”€ Screenshot Capture â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def capture_screenshot(
        self,
        region: Optional[ScreenRegion] = None,
        save: bool = False,
    ) -> Optional[Any]:
        """Capture a screenshot of the screen or a region."""
        try:
            import mss
            import numpy as np

            with mss.mss() as sct:
                if region:
                    monitor = {
                        "left": region.x,
                        "top": region.y,
                        "width": region.width,
                        "height": region.height,
                    }
                else:
                    monitor = sct.monitors[1]  # Primary monitor

                screenshot = sct.grab(monitor)
                img = np.array(screenshot)

                if save:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    path = self._screenshot_dir / f"screenshot_{timestamp}.png"
                    from PIL import Image
                    Image.fromarray(img).save(str(path))
                    logger.debug(f"Screenshot saved: {path}")

                return img

        except Exception as e:
            logger.error(f"Screenshot capture error: {e}")
            return None

    # â”€â”€ OCR â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def extract_text(
        self,
        image: Any = None,
        screenshot: bool = True,
        region: Optional[ScreenRegion] = None,
    ) -> list[DetectedText]:
        """Extract text from screen or image."""
        if image is None and screenshot:
            image = await self.capture_screenshot(region=region)

        if image is None:
            return []

        if self._ocr_engine is None:
            logger.warning("No OCR engine available")
            return []

        try:
            if self._ocr_engine == "tesseract":
                return await self._ocr_tesseract(image)
            else:
                return await self._ocr_paddle(image)
        except Exception as e:
            logger.error(f"OCR error: {e}")
            return []

    async def _ocr_paddle(self, image: Any) -> list[DetectedText]:
        """OCR using PaddleOCR."""
        import numpy as np

        if len(image.shape) == 3 and image.shape[2] == 4:
            image = image[:, :, :3]

        results = self._ocr_engine.ocr(np.array(image), cls=True)
        texts = []

        if results and results[0]:
            for line in results[0]:
                box = line[0]
                text = line[1][0]
                confidence = line[1][1]

                x_min = int(min(p[0] for p in box))
                y_min = int(min(p[1] for p in box))
                x_max = int(max(p[0] for p in box))
                y_max = int(max(p[1] for p in box))

                texts.append(DetectedText(
                    content=text,
                    confidence=confidence,
                    region=ScreenRegion(x_min, y_min, x_max - x_min, y_max - y_min),
                ))

        return texts

    async def _ocr_tesseract(self, image: Any) -> list[DetectedText]:
        """OCR using Tesseract."""
        import pytesseract
        from PIL import Image
        import numpy as np

        if isinstance(image, np.ndarray):
            pil_image = Image.fromarray(image)
        else:
            pil_image = image

        data = pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.DICT)
        texts = []

        for i, text in enumerate(data["text"]):
            if text.strip():
                texts.append(DetectedText(
                    content=text.strip(),
                    confidence=float(data["conf"][i]) / 100,
                    region=ScreenRegion(
                        data["left"][i],
                        data["top"][i],
                        data["width"][i],
                        data["height"][i],
                    ),
                ))

        return texts

    # â”€â”€ Object Detection â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def detect_objects(
        self,
        image: Any = None,
        screenshot: bool = True,
        confidence_threshold: float = 0.5,
    ) -> list[DetectedObject]:
        """Detect objects in an image or screenshot."""
        if not self._yolo_model:
            return []

        if image is None and screenshot:
            image = await self.capture_screenshot()

        if image is None:
            return []

        try:
            results = self._yolo_model(image, conf=confidence_threshold)
            objects = []

            for result in results:
                for box in result.boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                    objects.append(DetectedObject(
                        label=result.names[int(box.cls[0])],
                        confidence=float(box.conf[0]),
                        region=ScreenRegion(x1, y1, x2 - x1, y2 - y1),
                        class_id=int(box.cls[0]),
                    ))

            return objects

        except Exception as e:
            logger.error(f"Object detection error: {e}")
            return []

    # â”€â”€ UI Element Recognition â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def recognize_ui_elements(
        self, image: Any = None
    ) -> list[UIElement]:
        """Recognize UI elements on screen."""
        elements = []

        if image is None:
            image = await self.capture_screenshot()

        if image is None:
            return elements

        # Use OCR to find text-based UI elements
        texts = await self.extract_text(image=image, screenshot=False)

        # Common UI patterns
        button_patterns = ["ok", "cancel", "close", "save", "submit", "apply", "yes", "no"]
        menu_patterns = ["file", "edit", "view", "tools", "help", "window"]

        for detected in texts:
            text_lower = detected.content.lower().strip()

            # Detect buttons
            if text_lower in button_patterns or len(detected.content) < 20:
                elements.append(UIElement(
                    element_type="button" if text_lower in button_patterns else "text",
                    label=detected.content,
                    region=detected.region,
                    interactive=True,
                    properties={"confidence": detected.confidence},
                ))

            # Detect menus
            if text_lower in menu_patterns:
                elements.append(UIElement(
                    element_type="menu",
                    label=detected.content,
                    region=detected.region,
                    interactive=True,
                ))

        # Use window info for active window detection
        try:
            import win32gui
            hwnd = win32gui.GetForegroundWindow()
            rect = win32gui.GetWindowRect(hwnd)
            title = win32gui.GetWindowText(hwnd)

            elements.append(UIElement(
                element_type="window",
                label=title,
                region=ScreenRegion(rect[0], rect[1], rect[2] - rect[0], rect[3] - rect[1]),
                interactive=True,
                properties={"hwnd": hwnd},
            ))
        except Exception:
            pass

        return elements

    # â”€â”€ Full Analysis â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def analyze_screen(
        self,
        region: Optional[ScreenRegion] = None,
        include_objects: bool = False,
    ) -> ScreenAnalysis:
        """Perform complete screen analysis."""
        analysis = ScreenAnalysis()

        screenshot = await self.capture_screenshot(region=region)
        if screenshot is None:
            return analysis

        analysis.screenshot_path = str(self._screenshot_dir / f"analysis_{datetime.now():%Y%m%d_%H%M%S}.png")
        analysis.resolution = (screenshot.shape[1], screenshot.shape[0])

        # Active window
        try:
            import win32gui
            analysis.active_window = win32gui.GetWindowText(win32gui.GetForegroundWindow())
        except Exception:
            pass

        # OCR
        analysis.detected_text = await self.extract_text(image=screenshot, screenshot=False)

        # UI elements
        analysis.ui_elements = await self.recognize_ui_elements(image=screenshot)

        # Object detection
        if include_objects and self._yolo_model:
            analysis.detected_objects = await self.detect_objects(image=screenshot, screenshot=False)

        # Generate summary
        text_content = " ".join(t.content for t in analysis.detected_text[:20])
        analysis.summary = (
            f"Window: {analysis.active_window or 'Unknown'}. "
            f"Text detected: {len(analysis.detected_text)} elements. "
            f"UI elements: {len(analysis.ui_elements)}. "
            f"Content preview: {text_content[:200]}"
        )

        self._last_capture = analysis
        return analysis

    # â”€â”€ Monitoring â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    async def start_monitoring(self, interval_ms: Optional[int] = None) -> None:
        """Start periodic screen monitoring."""
        self._monitoring = True
        interval = (interval_ms or self._capture_interval_ms) / 1000
        logger.info(f"Vision monitoring started (interval={interval}s)")

        while self._monitoring:
            try:
                analysis = await self.analyze_screen()
                await self._on_screen_update(analysis)
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Vision monitoring error: {e}")
                await asyncio.sleep(interval)

    async def _on_screen_update(self, analysis: ScreenAnalysis) -> None:
        """Handle screen update events."""
        if self.db:
            try:
                import json
                self.db.execute(
                    "INSERT INTO events (event_type, severity, source, message, data) VALUES (?, ?, ?, ?, ?)",
                    ("screen_update", "info", "vision_engine",
                     f"Screen analyzed: {analysis.active_window}",
                     json.dumps({"text_count": len(analysis.detected_text), "ui_count": len(analysis.ui_elements)})),
                )
            except Exception:
                pass

    def stop_monitoring(self) -> None:
        """Stop screen monitoring."""
        self._monitoring = False

    # â”€â”€ Utility â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def get_status(self) -> dict:
        """Get vision engine status."""
        return {
            "ocr_available": self._ocr_engine is not None,
            "yolo_available": self._yolo_model is not None,
            "monitoring": self._monitoring,
            "last_capture": self._last_capture.timestamp.isoformat() if self._last_capture else None,
            "capture_interval_ms": self._capture_interval_ms,
        }

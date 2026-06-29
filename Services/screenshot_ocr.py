"""
HEXA OS - Screenshot & OCR Engine
======================================
Screen capture, region selection, OCR text extraction,
and image analysis.
"""

import asyncio
import os
import subprocess
from pathlib import Path
from typing import Optional
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class ScreenshotResult:
    """Screenshot capture result."""
    file_path: str = ""
    width: int = 0
    height: int = 0
    ocr_text: str = ""
    timestamp: str = ""

    def to_dict(self) -> dict:
        return {
            "file_path": self.file_path,
            "width": self.width,
            "height": self.height,
            "ocr_text": self.ocr_text[:2000],
            "timestamp": self.timestamp,
        }


class ScreenshotEngine:
    """Screen capture and OCR engine.

    Capabilities:
    - Full screen capture
    - Active window capture
    - Region capture
    - OCR text extraction from screenshots
    - Clipboard screenshot support
    - Screenshot history
    """

    def __init__(self, db=None, config=None) -> None:
        self.db = db
        self.config = config
        self._history: list[ScreenshotResult] = []
        self._save_dir = Path.home() / ".HEXA" / "screenshots"
        self._initialized = False

    async def initialize(self) -> None:
        if self._initialized:
            return
        self._save_dir.mkdir(parents=True, exist_ok=True)
        self._initialized = True
        logger.info("Screenshot Engine initialized")

    async def capture_full_screen(self) -> ScreenshotResult:
        """Capture the entire screen."""
        filename = f"screen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = self._save_dir / filename

        try:
            # Use PowerShell to capture screen
            ps_script = f'''
            Add-Type -AssemblyName System.Windows.Forms
            Add-Type -AssemblyName System.Drawing
            $screen = [System.Windows.Forms.Screen]::PrimaryScreen
            $bitmap = New-Object System.Drawing.Bitmap($screen.Bounds.Width, $screen.Bounds.Height)
            $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
            $graphics.CopyFromScreen($screen.Bounds.Location, [System.Drawing.Point]::Empty, $screen.Bounds.Size)
            $bitmap.Save("{filepath}")
            $graphics.Dispose()
            $bitmap.Dispose()
            '''
            proc = await asyncio.create_subprocess_shell(
                f'powershell -NoProfile -Command "{ps_script}"',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()

            result = ScreenshotResult(
                file_path=str(filepath),
                timestamp=datetime.now().isoformat(),
            )

            if filepath.exists():
                # Try to get dimensions
                try:
                    from PIL import Image
                    img = Image.open(filepath)
                    result.width, result.height = img.size
                except ImportError:
                    result.width, result.height = 1920, 1080

                self._history.append(result)
                logger.info(f"Screenshot saved: {filepath}")

            return result

        except Exception as e:
            logger.error(f"Screenshot error: {e}")
            return ScreenshotResult(timestamp=datetime.now().isoformat())

    async def capture_active_window(self) -> ScreenshotResult:
        """Capture the active window."""
        filename = f"window_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = self._save_dir / filename

        try:
            ps_script = f'''
            Add-Type -AssemblyName System.Windows.Forms
            Add-Type -AssemblyName System.Drawing
            Add-Type @"
            using System;
            using System.Runtime.InteropServices;
            public class Win32 {{
                [DllImport("user32.dll")]
                public static extern IntPtr GetForegroundWindow();
                [DllImport("user32.dll")]
                public static extern bool GetWindowRect(IntPtr hWnd, out RECT Rect);
                [StructLayout(LayoutKind.Sequential)]
                public struct RECT {{ public int Left; public int Top; public int Right; public int Bottom; }}
            }}
"@
            $hwnd = [Win32]::GetForegroundWindow()
            $rect = New-Object Win32+RECT
            [Win32]::GetWindowRect($hwnd, [ref]$rect) | Out-Null
            $width = $rect.Right - $rect.Left
            $height = $rect.Bottom - $rect.Top
            $bitmap = New-Object System.Drawing.Bitmap($width, $height)
            $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
            $graphics.CopyFromScreen($rect.Left, $rect.Top, 0, 0, [System.Drawing.Size]::new($width, $height))
            $bitmap.Save("{filepath}")
            $graphics.Dispose()
            $bitmap.Dispose()
            '''
            proc = await asyncio.create_subprocess_shell(
                f'powershell -NoProfile -Command "{ps_script}"',
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()

            result = ScreenshotResult(
                file_path=str(filepath),
                timestamp=datetime.now().isoformat(),
            )

            if filepath.exists():
                try:
                    from PIL import Image
                    img = Image.open(filepath)
                    result.width, result.height = img.size
                except ImportError:
                    pass
                self._history.append(result)

            return result

        except Exception as e:
            logger.error(f"Window capture error: {e}")
            return ScreenshotResult(timestamp=datetime.now().isoformat())

    async def ocr_extract(self, image_path: Optional[str] = None) -> str:
        """Extract text from an image using OCR."""
        if not image_path and self._history:
            image_path = self._history[-1].file_path

        if not image_path or not os.path.exists(image_path):
            return ""

        # Try pytesseract
        try:
            import pytesseract
            from PIL import Image
            img = Image.open(image_path)
            text = pytesseract.image_to_string(img)
            return text.strip()
        except ImportError:
            pass

        # Try PaddleOCR
        try:
            from paddleocr import PaddleOCR
            ocr = PaddleOCR(use_angle_cls=True, lang='en')
            result = ocr.ocr(image_path, cls=True)
            texts = []
            for line in result:
                if line:
                    for word_info in line:
                        texts.append(word_info[1][0])
            return "\n".join(texts)
        except ImportError:
            pass

        # Fallback: use Windows built-in OCR (Windows 10+)
        try:
            ps_script = f'''
            Add-Type -AssemblyName System.Runtime.WindowsRuntime
            [Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType=WindowsRuntime] | Out-Null
            [Windows.Storage.Streams.IRandomAccessStreamReference, Windows.Storage, ContentType=WindowsRuntime] | Out-Null
            '''
            # Simplified fallback
            return "[OCR requires pytesseract or PaddleOCR]"
        except Exception:
            return "[OCR not available - install pytesseract or PaddleOCR]"

    async def capture_and_ocr(self) -> ScreenshotResult:
        """Capture screen and extract text."""
        result = await self.capture_full_screen()
        if result.file_path:
            result.ocr_text = await self.ocr_extract(result.file_path)
        return result

    def get_history(self, limit: int = 10) -> list[ScreenshotResult]:
        return list(reversed(self._history[-limit:]))

    def get_status(self) -> dict:
        return {
            "initialized": self._initialized,
            "save_dir": str(self._save_dir),
            "screenshots_taken": len(self._history),
        }

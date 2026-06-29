"""
HEXA OS - Plugin Manager
==============================
Dynamic plugin loading, lifecycle management, and SDK.
"""

import importlib
import importlib.util
import sys
import json
from pathlib import Path
from typing import Optional, Any, Callable
from datetime import datetime
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class PluginManifest:
    """Plugin metadata from manifest."""
    id: str = ""
    name: str = ""
    version: str = ""
    description: str = ""
    author: str = ""
    permissions: list[str] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)
    entry_point: str = "plugin.py"
    enabled: bool = True


@dataclass
class PluginState:
    """Runtime state of a plugin."""
    manifest: PluginManifest = field(default_factory=PluginManifest)
    status: str = "unloaded"  # unloaded, loaded, active, error
    instance: Any = None
    loaded_at: Optional[datetime] = None
    error: Optional[str] = None
    config: dict = field(default_factory=dict)


class PluginSDK:
    """SDK for plugin developers to interact with HEXA OS."""

    def __init__(self, core: Any = None) -> None:
        self.core = core

    @property
    def memory(self):
        return self.core.memory_engine if self.core else None

    @property
    def context(self):
        return self.core.context_engine if self.core else None

    @property
    def automation(self):
        return self.core.automation_engine if self.core else None

    @property
    def voice(self):
        return self.core.voice_engine if self.core else None

    @property
    def vision(self):
        return self.core.vision_engine if self.core else None

    @property
    def terminal(self):
        return self.core.terminal if self.core else None

    @property
    def clipboard(self):
        return self.core.clipboard if self.core else None

    @property
    def calculator(self):
        return self.core.calculator if self.core else None

    @property
    def notes(self):
        return self.core.notes if self.core else None

    @property
    def vault(self):
        return self.core.vault if self.core else None

    @property
    def finance(self):
        return self.core.finance if self.core else None

    @property
    def translator(self):
        return self.core.translator if self.core else None

    @property
    def doc_parser(self):
        return self.core.doc_parser if self.core else None

    @property
    def email(self):
        return self.core.email if self.core else None

    @property
    def calendar(self):
        return self.core.calendar if self.core else None

    @property
    def benchmark(self):
        return self.core.benchmark if self.core else None

    @property
    def pomodoro(self):
        return self.core.pomodoro if self.core else None

    @property
    def system_cleaner(self):
        return self.core.system_cleaner if self.core else None

    @property
    def screenshot_engine(self):
        return self.core.screenshot_engine if self.core else None

    @property
    def web_search(self):
        return self.core.web_search if self.core else None

    @property
    def news(self):
        return self.core.news_engine if self.core else None

    @property
    def weather(self):
        return self.core.weather_engine if self.core else None

    @property
    def ai_hub(self):
        return self.core.ai_hub if self.core else None

    @property
    def config(self):
        return self.core.config if self.core else None

    async def register_command(self, name: str, handler: Callable, description: str = "") -> None:
        """Register a custom command."""
        if self.core:
            self.core.register_command(name, handler, description)

    async def register_intent(self, intent_name: str, handler: Callable) -> None:
        """Register a custom intent handler."""
        if self.core:
            self.core.register_intent(intent_name, handler)

    def log(self, message: str, level: str = "info") -> None:
        """Log a message."""
        getattr(logger, level)(f"[Plugin] {message}")


class PluginManager:
    """Manages plugin discovery, loading, lifecycle, and communication."""

    def __init__(self, db=None, config=None, core: Any = None) -> None:
        self.db = db
        self.config = config
        self.core = core
        self.sdk = PluginSDK(core)
        self.plugins_dir = Path("Plugins")
        self._plugins: dict[str, PluginState] = {}
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize the plugin manager."""
        if self._initialized:
            return

        self.plugins_dir.mkdir(parents=True, exist_ok=True)
        await self._discover_plugins()
        await self._load_enabled_plugins()
        self._initialized = True
        logger.info(f"Plugin Manager initialized ({len(self._plugins)} plugins)")

    async def _discover_plugins(self) -> None:
        """Discover plugins in the plugins directory."""
        for plugin_dir in self.plugins_dir.iterdir():
            if plugin_dir.is_dir():
                manifest_path = plugin_dir / "manifest.json"
                if manifest_path.exists():
                    try:
                        with open(manifest_path, "r") as f:
                            data = json.load(f)
                        manifest = PluginManifest(**{
                            k: v for k, v in data.items()
                            if k in PluginManifest.__dataclass_fields__
                        })
                        state = PluginState(manifest=manifest)
                        self._plugins[manifest.id] = state
                        logger.debug(f"Discovered plugin: {manifest.name}")
                    except Exception as e:
                        logger.error(f"Plugin manifest error in {plugin_dir}: {e}")

    async def _load_enabled_plugins(self) -> None:
        """Load all enabled plugins."""
        for plugin_id, state in self._plugins.items():
            if state.manifest.enabled:
                await self.load_plugin(plugin_id)

    async def load_plugin(self, plugin_id: str) -> bool:
        """Load a specific plugin."""
        state = self._plugins.get(plugin_id)
        if not state:
            logger.error(f"Plugin not found: {plugin_id}")
            return False

        plugin_dir = self.plugins_dir / plugin_id
        entry_point = plugin_dir / state.manifest.entry_point

        if not entry_point.exists():
            state.status = "error"
            state.error = f"Entry point not found: {entry_point}"
            return False

        try:
            # Validate permissions
            if self.core and hasattr(self.core, 'security_manager'):
                if not self.core.security_manager.validate_plugin_permissions(
                    state.manifest.permissions
                ):
                    state.status = "error"
                    state.error = "Permission validation failed"
                    return False

            # Load the plugin module
            spec = importlib.util.spec_from_file_location(
                f"HEXA_plugin_{plugin_id}",
                str(entry_point),
            )
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                sys.modules[f"HEXA_plugin_{plugin_id}"] = module
                spec.loader.exec_module(module)

                # Instantiate the plugin
                if hasattr(module, "Plugin"):
                    plugin_class = module.Plugin
                    instance = plugin_class(sdk=self.sdk)
                    if hasattr(instance, "initialize"):
                        await instance.initialize()

                    state.instance = instance
                    state.status = "active"
                    state.loaded_at = datetime.now()
                    logger.info(f"Plugin loaded: {state.manifest.name}")
                    return True
                else:
                    state.status = "error"
                    state.error = "No Plugin class found in entry point"
                    return False

        except Exception as e:
            state.status = "error"
            state.error = str(e)
            logger.error(f"Plugin load error ({plugin_id}): {e}")
            return False

        return False

    async def unload_plugin(self, plugin_id: str) -> bool:
        """Unload a plugin."""
        state = self._plugins.get(plugin_id)
        if not state or not state.instance:
            return False

        try:
            if hasattr(state.instance, "shutdown"):
                await state.instance.shutdown()
            state.status = "unloaded"
            state.instance = None
            logger.info(f"Plugin unloaded: {plugin_id}")
            return True
        except Exception as e:
            logger.error(f"Plugin unload error: {e}")
            return False

    async def reload_plugin(self, plugin_id: str) -> bool:
        """Reload a plugin."""
        await self.unload_plugin(plugin_id)
        return await self.load_plugin(plugin_id)

    def get_plugin(self, plugin_id: str) -> Optional[PluginState]:
        """Get a plugin state."""
        return self._plugins.get(plugin_id)

    def list_plugins(self) -> list[dict]:
        """List all plugins and their status."""
        return [
            {
                "id": state.manifest.id,
                "name": state.manifest.name,
                "version": state.manifest.version,
                "status": state.status,
                "enabled": state.manifest.enabled,
            }
            for state in self._plugins.values()
        ]

    def get_status(self) -> dict:
        """Get plugin manager status."""
        statuses = {}
        for state in self._plugins.values():
            statuses[state.status] = statuses.get(state.status, 0) + 1
        return {
            "total": len(self._plugins),
            "statuses": statuses,
            "initialized": self._initialized,
        }

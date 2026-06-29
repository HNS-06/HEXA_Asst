"""
HEXA OS - Plugin SDK Template
=================================
Template for creating HEXA OS plugins.
"""


class Plugin:
    """Base plugin class. Inherit from this to create a plugin."""

    def __init__(self, sdk=None):
        self.sdk = sdk
        self.name = "Template Plugin"
        self.version = "1.0.0"

    async def initialize(self):
        """Called when the plugin is loaded."""
        if self.sdk:
            self.sdk.log(f"{self.name} initialized")

        # Register custom commands
        if self.sdk:
            await self.sdk.register_command(
                "template_command",
                self.handle_command,
                "A template command from the plugin"
            )

    async def shutdown(self):
        """Called when the plugin is unloaded."""
        if self.sdk:
            self.sdk.log(f"{self.name} shutdown")

    async def handle_command(self, parameters):
        """Handle a custom command."""
        return {"status": "executed", "plugin": self.name}

# HEXA OS - Plugin SDK Documentation

## Creating a Plugin

### 1. Create Plugin Directory

Create a new directory under `Plugins/` with your plugin name:

```
Plugins/my_plugin/
    manifest.json
    plugin.py
```

### 2. Create manifest.json

```json
{
    "id": "my_plugin",
    "name": "My Plugin",
    "version": "1.0.0",
    "description": "Description of what my plugin does",
    "author": "Your Name",
    "permissions": ["read_files"],
    "dependencies": [],
    "entry_point": "plugin.py",
    "enabled": true
}
```

### 3. Create plugin.py

```python
class Plugin:
    def __init__(self, sdk=None):
        self.sdk = sdk

    async def initialize(self):
        """Called when the plugin is loaded."""
        self.sdk.log("Plugin initialized!")
        await self.sdk.register_command("my_command", self.my_handler)

    async def shutdown(self):
        """Called when the plugin is unloaded."""
        self.sdk.log("Plugin shutdown!")

    async def my_handler(self, parameters):
        """Handle the my_command."""
        return {"result": "success"}
```

## Available SDK Methods

### Logging
```python
self.sdk.log("Message", level="info")
```

### Memory
```python
# Store a memory
await self.sdk.memory.store_memory("content", category="long_term")

# Recall memories
memories = await self.sdk.memory.recall("query", top_k=5)
```

### Context
```python
# Get current system context
context = self.sdk.context.get_current_context()
```

### Automation
```python
# Launch an app
result = await self.sdk.automation.launch_application("chrome")

# Run a command
result = await self.sdk.automation.run_command("dir")
```

### Voice
```python
# Speak text
await self.sdk.voice.speak("Hello from my plugin!")
```

### Register Commands
```python
await self.sdk.register_command("command_name", handler, "Description")
```

### Register Intents
```python
await self.sdk.register_intent("custom_intent", handler)
```

## Permissions

Available permissions:
- `read_files` - Read file system
- `write_files` - Write to file system
- `execute_commands` - Run terminal commands
- `launch_apps` - Launch applications
- `voice_access` - Use voice engine
- `network_access` - Access network

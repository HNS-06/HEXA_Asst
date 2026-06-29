"""Quick test of all new engines."""
import asyncio
import sys
sys.path.insert(0, '.')

async def test():
    from Services.network_scanner import NetworkScanner
    from Services.wifi_scanner import WiFiScanner
    from Services.hotspot_manager import HotspotManager
    from Services.github_integration import GitHubIntegration
    from Services.app_launcher import AppLauncher
    from Services.web_search import WebSearchEngine
    from Services.file_search import FileSearchEngine

    # Test Network Scanner
    ns = NetworkScanner()
    await ns.initialize()
    info = await ns.get_local_info()
    print(f"Network Scanner: local_ip={info['local_ip']}, subnet={info['subnet']}")

    # Test WiFi Scanner
    ws = WiFiScanner()
    await ws.initialize()
    print(f"WiFi Scanner: initialized")

    # Test Hotspot Manager
    hm = HotspotManager()
    await hm.initialize()
    print(f"Hotspot Manager: active={hm.status.is_active}")

    # Test GitHub
    gh = GitHubIntegration()
    await gh.initialize()
    print(f"GitHub: authenticated={gh._token is not None}")

    # Test App Launcher
    al = AppLauncher()
    await al.initialize()
    apps = await al.search_apps('code')
    print(f"App Launcher: found {len(apps)} apps matching 'code'")

    # Test Web Search
    ws2 = WebSearchEngine()
    await ws2.initialize()
    print(f"Web Search: initialized")

    # Test File Search
    fs = FileSearchEngine()
    await fs.initialize()
    resp = await fs.search('config', search_path='.', max_results=5)
    print(f"File Search: found {resp.total_found} files matching 'config' ({resp.search_time_ms:.0f}ms)")

    print()
    print("All new engines working!")

asyncio.run(test())

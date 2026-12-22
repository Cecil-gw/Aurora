import json
import os
import re
from ipaddress import IPv4Address
from pathlib import Path

from core import pairing_store
from utils.system_utils import resource_path


def location():
    return Path(os.environ["LOCALAPPDATA"])/"SmartCast"/"endpoint.json"


def current():
    file = location()
    if not file.exists():
        file = resource_path("AirCast/assets/remote.json")
    return json.loads(file.read_text())


def parse(value):
    host, pin, key = value.strip().split("|")
    if not re.fullmatch("[a-f0-9]{64}", pin) or not re.fullmatch("[a-f0-9]{32}|[a-f0-9]{64}", key):
        raise ValueError("Invalid invitation")
    return {"host":str(IPv4Address(host)), "sha256":pin}, key


async def version(cfg):
    import aiohttp
    pin = aiohttp.Fingerprint(bytes.fromhex(cfg["sha256"]))
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as client:
        async with client.get(f'https://{IPv4Address(cfg["host"])}:8443/health',
                              ssl=pin, allow_redirects=False) as reply:
            if reply.status != 200:
                raise ValueError("服务暂时不可用")
            return tuple(map(int,(await reply.json())["release"].split(".")))


async def request(cfg, action, token):
    import aiohttp
    pin = aiohttp.Fingerprint(bytes.fromhex(cfg["sha256"]))
    headers = {"X-Invite":token} if action=="redeem" else {"Authorization":"Bearer "+token}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=8)) as client:
        async with client.post(f'https://{IPv4Address(cfg["host"])}:8443/v1/access/{action}',
                               headers=headers, ssl=pin, allow_redirects=False) as reply:
            if reply.status != 200:
                if reply.status==403:
                    raise ValueError("邀请码无效、已兑换或已过期" if action=="redeem" else "此授权没有管理权限")
                if reply.status==404:
                    raise ValueError("当前服务未启用邀请管理，扫码投屏仍可使用")
                raise ValueError(f"服务器返回 HTTP {reply.status}")
            return await reply.json()


async def activate(value):
    import aiohttp
    try:
        cfg, key = parse(value)
    except ValueError:
        raise ValueError("请粘贴完整邀请码或按提示输入服务器配置") from None
    pin = bytes.fromhex(cfg["sha256"])
    guest = len(key)==32
    if guest and pairing_store.read(pin):
        raise ValueError("此服务器已有授权，请先解除旧授权")
    if guest:
        key = (await request(cfg,"redeem",key))["key"]
    else:
        if await version(cfg) >= (0,5,0):
            await request(cfg,"list",key)
        else:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6)) as client:
                async with client.ws_connect(f'wss://{cfg["host"]}:8443/v1/desktop',
                        ssl=aiohttp.Fingerprint(pin),headers={"Authorization":"Bearer "+key}) as ws:
                    if (await ws.receive_json(timeout=4)).get("type")!="code":
                        raise ValueError("桌面令牌未通过验证")
    cfg["guest"] = guest
    pairing_store.save(pin,key)
    location().write_text(json.dumps(cfg))

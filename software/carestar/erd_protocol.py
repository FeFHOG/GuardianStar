# -*- coding: utf-8 -*-
"""与《守护星 Guardian Star 项目 ERD v2.1》对齐的消息结构。

用途：给松果 CAM 本地总线 / 云端 / 家属端队友对接做准备。
本模块只依赖标准库；所有构造函数返回普通 dict（可直接 json.dumps）。
publish() 把消息以 JSON Lines 追加写入本地总线文件，供其他模块读取。
"""
import json
import os
import time
import uuid

# 默认总线文件；可用环境变量 CARESTAR_ERD_FILE 覆盖
_BUS_FILE = os.environ.get("CARESTAR_ERD_FILE", "/maixapp/apps/carestar/run/erd_bus.jsonl")
_FALLBACK_FILE = "/tmp/carestar_erd_bus.jsonl"

# ERD 中约定的风险等级 / 区域 / 指令枚举
RISK_HIGH = "HIGH"
RISK_MEDIUM = "MEDIUM"
RISK_LOW = "LOW"
ZONE_CENTER = "CENTER"
ZONE_LEFT = "LEFT"
ZONE_RIGHT = "RIGHT"
CMD_STOP = "STOP"
CMD_AVOID_LEFT = "AVOID_LEFT"
CMD_AVOID_RIGHT = "AVOID_RIGHT"


def new_trace_id(prefix="req"):
    """生成唯一 trace_id，例如 req_20261219120000a1b2c3"""
    return "%s_%s%s" % (prefix, time.strftime("%Y%m%d%H%M%S"), uuid.uuid4().hex[:6])


def now_ms():
    return int(time.time() * 1000)


# ---------------------------------------------------------------------------
# 3.2.1 语音识别与定向应用唤醒
# ---------------------------------------------------------------------------
def call_application(trace_id, intent, slots, raw_text=""):
    """Call_Application { trace_id, intent, slots, raw_text }"""
    return {
        "trace_id": trace_id,
        "intent": intent,
        "slots": slots if slots is not None else {},
        "raw_text": raw_text or "",
    }


# ---------------------------------------------------------------------------
# 3.2.3 障碍物检测、距离测算与语音报警
# ---------------------------------------------------------------------------
def emergency_param(trace_id, risk_level=RISK_HIGH, category="steps", distance_m=-1,
                    zone=ZONE_CENTER, command=CMD_STOP, tts_text="", timestamp_ms=None):
    """Emergency_Param { trace_id, risk_level, category, distance_m, zone, command, tts_text, timestamp_ms }
    distance_m：无超声波测距时按 ERD 约定传 -1，禁止传 0。"""
    return {
        "trace_id": trace_id,
        "risk_level": risk_level,
        "category": category,
        "distance_m": float(distance_m),
        "zone": zone,
        "command": command,
        "tts_text": tts_text or "",
        "timestamp_ms": int(timestamp_ms if timestamp_ms is not None else now_ms()),
    }


def obstacle_alert(category, tts_text, risk_level=RISK_HIGH, distance_m=-1,
                   zone=ZONE_CENTER, command=CMD_STOP, trace_id=None, timestamp_ms=None):
    """障碍物/台阶/井盖报警：Call_Application(intent=OBSTACLE_ALERT, slots=Emergency_Param)"""
    tid = trace_id or new_trace_id("alert")
    slots = emergency_param(tid, risk_level=risk_level, category=category, distance_m=distance_m,
                            zone=zone, command=command, tts_text=tts_text, timestamp_ms=timestamp_ms)
    return call_application(tid, "OBSTACLE_ALERT", slots, tts_text)


# ---------------------------------------------------------------------------
# 3.2.4 公交实时信息预报
# ---------------------------------------------------------------------------
def bus_param(trace_id, station_name, line_name, direction):
    """Bus_Param { trace_id, station_name, line_name, direction }"""
    return {
        "trace_id": trace_id,
        "station_name": station_name or "",
        "line_name": line_name or "",
        "direction": direction or "",
    }


def bus_information(trace_id, remain_stops, remain_mins, next_interval_mins):
    """Bus_Information { trace_id, remain_stops, remain_mins, next_interval_mins }"""
    return {
        "trace_id": trace_id,
        "remain_stops": int(remain_stops),
        "remain_mins": float(remain_mins),
        "next_interval_mins": float(next_interval_mins),
    }


# ---------------------------------------------------------------------------
# 3.2.4 TTS 语音播报
# ---------------------------------------------------------------------------
def tts_calling_param(payload, tts_param=None, trace_id=None):
    """TTS_Calling_Param { trace_id, size, payload, tts_param }
    payload 为原始负载（字符串或 dict），size 为 UTF-8 JSON 字节数。"""
    tid = trace_id or new_trace_id("tts")
    if isinstance(payload, str):
        raw = payload
    else:
        raw = json.dumps(payload, ensure_ascii=False)
    return {
        "trace_id": tid,
        "size": len(raw.encode("utf-8")),
        "payload": payload,
        "tts_param": tts_param if tts_param is not None else {},
    }


# ---------------------------------------------------------------------------
# 3.2.6 外围危险感知
# ---------------------------------------------------------------------------
def alert_param(trace_id, sensor_type, risk_level, confidence, metrics=None,
                cooldown_sec=3, timestamp_ms=None, is_confirmed=False):
    """Alert_Param { trace_id, sensor_type, risk_level, confidence, metrics, cooldown_sec, timestamp_ms, is_confirmed }"""
    return {
        "trace_id": trace_id,
        "sensor_type": sensor_type,
        "risk_level": risk_level,
        "confidence": float(confidence),
        "metrics": metrics if metrics is not None else {},
        "cooldown_sec": int(cooldown_sec),
        "timestamp_ms": int(timestamp_ms if timestamp_ms is not None else now_ms()),
        "is_confirmed": bool(is_confirmed),
    }


# ---------------------------------------------------------------------------
# 本地总线落盘（JSON Lines），供队友/其他模块读取
# ---------------------------------------------------------------------------
def bus_file_path():
    return _BUS_FILE


def publish(message):
    """把 ERD 对齐的消息追加到本地总线文件；失败时尝试 /tmp，绝不抛异常。"""
    try:
        line = json.dumps(message, ensure_ascii=False)
    except Exception:
        return False
    for path in (_BUS_FILE, _FALLBACK_FILE):
        try:
            d = os.path.dirname(path)
            if d and not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
            return True
        except Exception:
            continue
    return False

def navigation_call(destination, said):
    return call_application(new_trace_id("req"), "NAV_DESTINATION",
                            {"destination": destination}, said)


class LocalBus:
    """同步投递给板上订阅者。JSONL 只用于记录，启动时不重放。"""

    def __init__(self):
        self.handlers = {}

    def subscribe(self, intent, handler):
        self.handlers[intent] = handler

    def publish(self, call):
        handler = self.handlers[call["intent"]]
        handler(call)
        publish(call)

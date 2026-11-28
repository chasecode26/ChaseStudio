#!/usr/bin/env python
# -*- coding: UTF-8 -*-

"""镜头边界检测与防闪帧时间戳吸附工具。"""

from __future__ import annotations

import os
import re
import subprocess
from bisect import bisect_left
from typing import Dict, List, Sequence, Tuple

from loguru import logger

PTS_TIME_RE = re.compile(r"pts_time:([0-9]+(?:\.[0-9]+)?)")
_SHOT_CACHE: Dict[Tuple[str, float, int, float, float], List[float]] = {}


def _get_ffmpeg_binary() -> str:
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    bundled = os.path.join(root_dir, "tools", "ffmpeg", "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    if os.path.exists(bundled):
        return bundled
    return "ffmpeg"


def detect_shot_boundaries(
    video_path: str,
    threshold: float = 0.3,
    min_shot_duration: float = 0.5,
    use_cache: bool = True,
) -> List[float]:
    """
    使用 FFmpeg scene 滤镜检测视频中的镜头切换时间点（秒）。
    结果按升序返回，并在进程内按文件修改时间与大小缓存。
    """
    if not video_path or not os.path.exists(video_path):
        return []

    abs_path = os.path.abspath(video_path)
    try:
        stat = os.stat(abs_path)
        cache_key = (abs_path, stat.st_mtime, stat.st_size, float(threshold), float(min_shot_duration))
    except OSError:
        cache_key = None

    if use_cache and cache_key and cache_key in _SHOT_CACHE:
        return list(_SHOT_CACHE[cache_key])

    ffmpeg_bin = _get_ffmpeg_binary()
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-nostats",
        "-i",
        abs_path,
        "-an",
        "-sn",
        "-dn",
        "-vf",
        f"select='gt(scene,{float(threshold):.3f})',showinfo",
        "-f",
        "null",
        "-",
    ]

    try:
        kwargs = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.PIPE,
            "text": True,
            "check": False,
        }
        if os.name == "nt":
            kwargs["encoding"] = "utf-8"
            kwargs["errors"] = "ignore"
        result = subprocess.run(cmd, **kwargs)
        stderr_text = result.stderr or ""
    except Exception as exc:
        logger.warning(f"镜头边界检测执行失败 ({os.path.basename(video_path)}): {exc}")
        return []

    raw_cuts: List[float] = []
    for match in PTS_TIME_RE.finditer(stderr_text):
        try:
            pts_sec = float(match.group(1))
        except ValueError:
            continue
        if pts_sec > 0.0:
            raw_cuts.append(pts_sec)

    cuts: List[float] = []
    for cut in sorted(raw_cuts):
        if not cuts or (cut - cuts[-1]) >= min_shot_duration:
            cuts.append(round(cut, 3))

    if use_cache and cache_key:
        _SHOT_CACHE[cache_key] = list(cuts)

    logger.info(f"镜头边界检测完成: {os.path.basename(video_path)} 共检测到 {len(cuts)} 个切镜点")
    return cuts


def _find_nearest_cut(target_sec: float, shot_cuts: Sequence[float], max_distance: float) -> float | None:
    if not shot_cuts or max_distance <= 0:
        return None
    idx = bisect_left(shot_cuts, target_sec)
    candidates: List[float] = []
    if idx < len(shot_cuts):
        candidates.append(shot_cuts[idx])
    if idx > 0:
        candidates.append(shot_cuts[idx - 1])

    best_cut = None
    best_dist = max_distance + 1e-9
    for cut in candidates:
        dist = abs(cut - target_sec)
        if dist <= best_dist:
            best_dist = dist
            best_cut = cut
    return best_cut


def snap_time_range_to_shots(
    start_sec: float,
    end_sec: float,
    shot_cuts: Sequence[float],
    snap_threshold_sec: float = 0.35,
    min_duration_sec: float = 0.5,
) -> Tuple[float, float]:
    """
    将片段起止时间吸附到阈值范围内的最近镜头切点，消除首尾 0.1~0.35s 的闪帧残影。
    若吸附后时长过短或区间反转，则安全回退到原区间。
    """
    if not shot_cuts or end_sec <= start_sec:
        return start_sec, end_sec

    new_start = start_sec
    new_end = end_sec

    nearest_start = _find_nearest_cut(start_sec, shot_cuts, snap_threshold_sec)
    if nearest_start is not None:
        new_start = max(0.0, nearest_start)

    nearest_end = _find_nearest_cut(end_sec, shot_cuts, snap_threshold_sec)
    if nearest_end is not None:
        new_end = max(0.0, nearest_end)

    if new_end - new_start < min_duration_sec:
        return start_sec, end_sec

    return round(new_start, 3), round(new_end, 3)


def _seconds_to_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours, rem = divmod(total_ms, 3600 * 1000)
    minutes, rem = divmod(rem, 60 * 1000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _timestamp_to_seconds(ts: str) -> float:
    normalized = str(ts or "").strip().replace(",", ".")
    parts = normalized.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return float(normalized)


def snap_timestamp_str_to_shots(
    timestamp_str: str,
    shot_cuts: Sequence[float],
    snap_threshold_sec: float = 0.35,
    min_duration_sec: float = 0.5,
) -> str:
    """将 'HH:MM:SS,mmm-HH:MM:SS,mmm' 格式的时间戳字符串吸附到镜头边界。"""
    if not shot_cuts or not timestamp_str or "-" not in timestamp_str:
        return timestamp_str
    try:
        start_str, end_str = timestamp_str.split("-", 1)
        start_sec = _timestamp_to_seconds(start_str)
        end_sec = _timestamp_to_seconds(end_str)
        snapped_start, snapped_end = snap_time_range_to_shots(
            start_sec,
            end_sec,
            shot_cuts,
            snap_threshold_sec=snap_threshold_sec,
            min_duration_sec=min_duration_sec,
        )
        if snapped_start == start_sec and snapped_end == end_sec:
            return timestamp_str
        return f"{_seconds_to_timestamp(snapped_start)}-{_seconds_to_timestamp(snapped_end)}"
    except Exception:
        return timestamp_str

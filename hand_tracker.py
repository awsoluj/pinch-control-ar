import time
import math
import threading
from dataclasses import dataclass
from typing import Optional, Dict, List, Tuple

import cv2
import mediapipe as mp
import numpy as np

EMA_ALPHA = 0.4
PINCH_ENTER_THRESHOLD = 0.35
PINCH_EXIT_THRESHOLD = 0.55
DEPTH_REFERENCE_WIDTH = 0.15
DEPTH_REFERENCE_Z = 6.0
MISS_GRACE_FRAMES = 12
WRIST_IDX = 0
MIDDLE_MCP_IDX = 9
THUMB_TIP_IDX = 4
INDEX_TIP_IDX = 8

SLOT_POOL = ('hand_0', 'hand_1')

@dataclass
class HandState:
    frame_id: int
    timestamp: float
    detected: bool = False
    pinch_point: Optional[tuple] = None
    is_pinching: bool = False
    pinch_just_started: bool = False
    pinch_just_ended: bool = False

class _PerHandSmoother:
    def __init__(self):
        self.smoothed_landmarks = None
        self.smoothed_pinch_dist = None
        self.smoothed_z = None
        self.was_pinching = False
        self.miss_count = 0
        self.last_wrist_pos: Optional[Tuple[float, float]] = None

class HandTracker:

    def __init__(self, camera_index: int = 0):
        self._camera_index = camera_index
        self._running = False
        self._thread: Optional[threading.Thread] = None

        self._latest_frame: Optional[np.ndarray] = None
        self._latest_states: Dict[str, HandState] = {}

        self._smoothers: Dict[str, _PerHandSmoother] = {}
        self._frame_counter = 0

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def get_latest(self):
        return self._latest_frame, self._latest_states

    def _run(self):
        import platform
        if platform.system() == 'Windows':
            cap = cv2.VideoCapture(self._camera_index, cv2.CAP_DSHOW)
        else:
            cap = cv2.VideoCapture(self._camera_index)

        if not cap.isOpened():
            print(f"[hand_tracker] ERROR: could not open camera index {self._camera_index}.")
        else:
            print(f"[hand_tracker] Camera {self._camera_index} opened successfully.")

        mp_hands = mp.solutions.hands
        hands = mp_hands.Hands(
            model_complexity=1,
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

        try:
            while self._running:
                ok, frame = cap.read()
                if not ok:
                    time.sleep(0.01)
                    continue

                frame = cv2.flip(frame, 1)
                self._frame_counter += 1
                frame_id = self._frame_counter
                timestamp = time.time()

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = hands.process(rgb)

                states = self._build_states(results, frame_id, timestamp)

                self._latest_frame = frame
                self._latest_states = states
        finally:
            cap.release()
            hands.close()

    def _match_detections_to_slots(self, detection_positions: List[Tuple[float, float]]
                                    ) -> Dict[int, str]:
        active_slots = [(name, sm.last_wrist_pos) for name, sm in self._smoothers.items()
                         if sm.last_wrist_pos is not None]

        assignment: Dict[int, str] = {}
        if active_slots:
            candidate_pairs = []
            for di, dpos in enumerate(detection_positions):
                for slot_name, spos in active_slots:
                    dist = math.hypot(dpos[0] - spos[0], dpos[1] - spos[1])
                    candidate_pairs.append((dist, di, slot_name))
            candidate_pairs.sort(key=lambda x: x[0])

            used_detections = set()
            used_slots = set()
            for dist, di, slot_name in candidate_pairs:
                if di in used_detections or slot_name in used_slots:
                    continue
                assignment[di] = slot_name
                used_detections.add(di)
                used_slots.add(slot_name)

        occupied_by_others = set(self._smoothers.keys()) - set(assignment.values())
        free_slots = [s for s in SLOT_POOL if s not in assignment.values()]
        preferred = [s for s in free_slots if s not in occupied_by_others]
        free_pool = preferred if preferred else free_slots

        for di in range(len(detection_positions)):
            if di in assignment:
                continue
            if free_pool:
                assignment[di] = free_pool.pop(0)

        return assignment

    def _build_states(self, results, frame_id, timestamp) -> Dict[str, HandState]:
        out: Dict[str, HandState] = {}

        detected_landmarks = []
        if results.multi_hand_landmarks:
            detected_landmarks = [h.landmark for h in results.multi_hand_landmarks]

        detection_positions = [(lm[WRIST_IDX].x, lm[WRIST_IDX].y) for lm in detected_landmarks]
        assignment = self._match_detections_to_slots(detection_positions)

        matched_slots = set(assignment.values())

        for di, landmarks in enumerate(detected_landmarks):
            slot_name = assignment.get(di)
            if slot_name is None:
                continue
            sm = self._smoothers.setdefault(slot_name, _PerHandSmoother())
            out[slot_name] = self._build_one_hand_state(landmarks, sm, frame_id, timestamp)

        for slot_name, sm in list(self._smoothers.items()):
            if slot_name in matched_slots:
                continue
            sm.miss_count += 1
            if sm.miss_count > MISS_GRACE_FRAMES:
                del self._smoothers[slot_name]
                continue
            out[slot_name] = HandState(frame_id=frame_id, timestamp=timestamp, detected=False,
                                        is_pinching=sm.was_pinching)

        return out

    def _build_one_hand_state(self, landmarks, sm: _PerHandSmoother, frame_id, timestamp) -> HandState:
        sm.miss_count = 0

        needed = (WRIST_IDX, MIDDLE_MCP_IDX, THUMB_TIP_IDX, INDEX_TIP_IDX)
        raw = {i: (landmarks[i].x, landmarks[i].y) for i in needed}

        if sm.smoothed_landmarks is None:
            sm.smoothed_landmarks = dict(raw)
        else:
            for i in needed:
                sx, sy = sm.smoothed_landmarks[i]
                rx, ry = raw[i]
                sm.smoothed_landmarks[i] = (
                    EMA_ALPHA * rx + (1 - EMA_ALPHA) * sx,
                    EMA_ALPHA * ry + (1 - EMA_ALPHA) * sy,
                )

        lm = sm.smoothed_landmarks
        sm.last_wrist_pos = lm[WRIST_IDX]

        wx, wy = lm[WRIST_IDX]
        mx, my = lm[MIDDLE_MCP_IDX]
        hand_size = max(math.hypot(mx - wx, my - wy), 1e-4)

        raw_estimated_z = DEPTH_REFERENCE_Z * (DEPTH_REFERENCE_WIDTH / hand_size)
        if sm.smoothed_z is None:
            sm.smoothed_z = raw_estimated_z
        else:
            sm.smoothed_z = EMA_ALPHA * raw_estimated_z + (1 - EMA_ALPHA) * sm.smoothed_z
        estimated_z = sm.smoothed_z

        tx, ty = lm[THUMB_TIP_IDX]
        ix, iy = lm[INDEX_TIP_IDX]
        raw_pinch_dist = math.hypot(ix - tx, iy - ty) / hand_size

        if sm.smoothed_pinch_dist is None:
            sm.smoothed_pinch_dist = raw_pinch_dist
        else:
            sm.smoothed_pinch_dist = EMA_ALPHA * raw_pinch_dist + (1 - EMA_ALPHA) * sm.smoothed_pinch_dist

        is_pinching = sm.was_pinching
        if not sm.was_pinching and sm.smoothed_pinch_dist < PINCH_ENTER_THRESHOLD:
            is_pinching = True
        elif sm.was_pinching and sm.smoothed_pinch_dist > PINCH_EXIT_THRESHOLD:
            is_pinching = False

        just_started = is_pinching and not sm.was_pinching
        just_ended = (not is_pinching) and sm.was_pinching
        sm.was_pinching = is_pinching

        pinch_point = ((tx + ix) / 2.0, (ty + iy) / 2.0, estimated_z)

        return HandState(
            frame_id=frame_id,
            timestamp=timestamp,
            detected=True,
            pinch_point=pinch_point,
            is_pinching=is_pinching,
            pinch_just_started=just_started,
            pinch_just_ended=just_ended,
        )
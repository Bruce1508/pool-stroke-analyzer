"""All tunable numbers live here.

Distances are expressed in upper-arm lengths (L), measured from the video itself,
so results do not depend on camera distance or resolution. Speeds are in L per second.

The rule thresholds at the bottom are starting guesses. Calibrate them against
your own labeled strokes (see `strokelab insights`) before trusting the flags.
"""

from dataclasses import asdict, dataclass


@dataclass
class Config:
    # Player and model
    arm: str = "right"  # stroking (back) arm: "right" or "left"
    model: str = "full"  # MediaPipe pose model: lite | full | heavy
    max_width: int = 960  # frames are downscaled to this width before pose inference
    crop: str = "none"  # "none" or "track": pose on a window that follows the player (D26)
    crop_step: int = 4  # track: lite model on every Nth frame to find the player
    crop_detect_width: int = 480  # track: width of the frames the lite model sees
    crop_margin: float = 0.15  # track: margin added on every side of the landmark box, share of its size
    crop_smooth_s: float = 0.5  # track: rolling median window over the box
    crop_min_share: float = 0.25  # track: smallest window, share of the frame, so a partial detection cannot shrink it to nothing
    num_poses: int = 2  # detect up to N people, keep the largest one
    upper_arm_cm: float | None = None  # optional, converts speeds to m/s

    # Keypoint cleaning
    min_visibility: float = 0.5
    max_gap_s: float = 0.2  # interpolate missing keypoints over gaps up to this long
    smooth_window_s: float = 0.06
    velocity_window_s: float = 0.08  # smoothed derivative used to find strokes
    still_window_s: float = 0.15  # heavier smoothing used to judge stillness (pause, finish)

    # Stroke detection
    min_peak_speed: float = 1.0  # L/s, forward speed a stroke must reach
    min_stroke_amplitude: float = 0.25  # L, forward travel a stroke must cover
    still_speed: float = 0.3  # L/s, below this the arm counts as still
    min_peak_distance_s: float = 0.25
    down_margin: float = 0.5  # shoulder within this many L of its lowest level = in stance
    max_gap_in_shot_s: float = 4.0
    max_finish_hold_s: float = 2.0
    head_window_after_contact_s: float = 0.3
    check_min_fps: float = 120.0  # setup check: slower clips make timing metrics coarse
    check_min_body_span: float = 0.5  # setup check: nose to the lower of wrist and hip, share of frame height
    check_max_axis_deg: float = 20.0  # setup check: stroke axis tilt from horizontal, side view
    check_min_arm_visible: float = 0.9  # setup check: share of stance frames with elbow and wrist visible
    reliability_match_window_s: float = 0.25  # harness: shots in two runs match when contact times differ by at most this

    # Rule thresholds (placeholders until calibrated)
    max_elbow_drop_pre_contact_pct: float = 5.0
    max_forearm_angle_deg: float = 10.0
    max_head_lift_pct: float = 5.0
    min_pause_ms: float = 150.0
    min_finish_hold_ms: float = 300.0
    min_arm_visibility: float = 0.6
    max_local_jitter_pct: float = 2.0  # % L, a shot's position metrics are not measured above this keypoint jitter (D21)

    def to_dict(self) -> dict:
        return asdict(self)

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
    backend: str = "mediapipe"  # pose backend: "mediapipe" or "rtmpose" (optional install, D33)
    model: str = "full"  # pose model size: lite | full | heavy (rtmpose: RTMPose s | m | x)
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
    filter: str = "savgol"  # keypoint smoothing: "savgol" (Savitzky-Golay) or "one_euro" (D23, not the default)
    one_euro_min_cutoff_hz: float = 2.0  # one_euro: cutoff when the point is still
    one_euro_beta: float = 5.0  # one_euro: cutoff increase per L/s of point speed
    one_euro_d_cutoff_hz: float = 1.0  # one_euro: cutoff of the speed estimate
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
    check_min_fps: float = 59.0  # setup check: 60 fps is the supported rate (D30); 59 admits 59.94 and 59.96 files
    check_min_arm_px: float = 60.0  # setup check: upper arm length in px at the pose model's input size (keypoint noise ~0.9 px / 1.5% L target)
    check_max_axis_deg: float = 20.0  # setup check: stroke axis tilt from horizontal, side view
    check_probe_s: float = 4.0  # setup check: seconds of video read to count repeated frames
    check_repeat_diff: float = 0.02  # repeats: a frame pair whose mean gray difference is above this has changed
    check_repeat_min_pairs: int = 10  # repeats: the one live phase must have at least this many changed pairs
    check_repeat_leak: float = 0.2  # repeats: no other phase may have more than this share of the live phase's changed pairs
    check_max_repeat: int = 6  # repeats: the largest repeat factor looked for
    check_min_arm_visible: float = 0.9  # setup check: share of stance frames with elbow and wrist visible
    contact_source: str = "proxy"  # "proxy" (peak speed) or "ball" (cue ball leaves its spot, falls back to the proxy; D25)
    ball_search_near_L: float = 0.3  # cue ball search window ahead of the bridge hand, in L: near edge
    ball_search_far_L: float = 6.0  # far edge
    ball_search_half_height_L: float = 1.5  # half height around the bridge hand
    ball_min_radius_L: float = 0.06  # ball radius range in L (a 5.7 cm ball against a 28 cm upper arm is about 0.1)
    ball_max_radius_L: float = 0.16
    ball_hough_votes: float = 12.0  # Hough accumulator threshold, lower finds fainter circles
    ball_min_brightness: float = 170.0  # gray level of a near-white cue ball
    ball_match_min_score: float = 0.6  # template match score for the ball to count as at rest
    ball_move_fraction: float = 0.25  # contact: the ball centre has moved this share of its diameter
    reliability_match_window_s: float = 0.25  # harness: shots in two runs match when contact times differ by at most this
    min_measured_per_group: int = 30  # app, What matters: fewer measured shots in the smaller of the hit and miss groups make a row a hint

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

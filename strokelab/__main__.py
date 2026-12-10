from .cli import main
from .pose import VideoError

try:
    main()
except VideoError as e:
    raise SystemExit(f"strokelab: {e}")

"""Public Instagram photo post fallback; Instagram can require a login."""
import sys

import instaloader


if len(sys.argv) != 3:
    raise SystemExit("Usage: photo.py <shortcode> <output-directory>")

shortcode, output = sys.argv[1:]
try:
    loader = instaloader.Instaloader(
        dirname_pattern=output,
        download_videos=False,
        download_video_thumbnails=False,
        download_comments=False,
        save_metadata=False,
        compress_json=False,
        post_metadata_txt_pattern="",
        quiet=True,
        max_connection_attempts=1,
        request_timeout=15,
    )
    post = instaloader.Post.from_shortcode(loader.context, shortcode)
    if post.mediacount > 10:
        raise SystemExit("Too many media items")
    loader.download_post(post, target="post")
except (instaloader.exceptions.InstaloaderException, OSError) as exc:
    raise SystemExit(f"Photo download failed: {exc}") from exc

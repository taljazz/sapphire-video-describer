
ENABLED = True
EMOJI = '🎬'
AVAILABLE_FUNCTIONS = ['describe_youtube_video']

TOOLS = [
    {
        "type": "function",
        "is_local": False,
        "network": True,
        "function": {
            "name": "describe_youtube_video",
            "description": "Describe a YouTube video for accessibility purposes. Fetches the video transcript, metadata, and thumbnail images (without downloading the video) then uses AI vision to generate a rich visual and content description. Supports Claude and Grok as vision providers with automatic fallback. Use when someone asks to describe, summarize, or make a YouTube video accessible. Supports 'timestamps' (scene-by-scene) or 'narrative' (flowing summary) output formats.",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "YouTube video URL or video ID"
                    },
                    "format": {
                        "type": "string",
                        "description": "Output format: 'timestamps' for scene-by-scene with timestamps, or 'narrative' for a flowing summary. Defaults to 'timestamps'."
                    }
                },
                "required": ["url"]
            }
        }
    }
]

SETTINGS = {
    'VIDEO_DESCRIBER_USE_GROK': True,
    'VIDEO_DESCRIBER_CLAUDE_API_KEY': '',
    'VIDEO_DESCRIBER_CLAUDE_MODEL': 'claude-sonnet-4-20250514',
    'VIDEO_DESCRIBER_GROK_API_KEY': '',
    'VIDEO_DESCRIBER_GROK_MODEL': 'grok-4-1-fast-reasoning',
    'VIDEO_DESCRIBER_FALLBACK_ENABLED': True,
    'VIDEO_DESCRIBER_MAX_TRANSCRIPT_CHARS': 15000,
}
SETTINGS_HELP = {
    'VIDEO_DESCRIBER_USE_GROK': 'On = use Grok (default). Off = use Claude as primary provider.',
    'VIDEO_DESCRIBER_CLAUDE_API_KEY': 'Anthropic API key for Claude Vision. Get yours at console.anthropic.com.',
    'VIDEO_DESCRIBER_CLAUDE_MODEL': 'Claude model for vision (e.g. claude-sonnet-4-20250514).',
    'VIDEO_DESCRIBER_GROK_API_KEY': 'xAI API key for Grok Vision. Get yours at console.x.ai.',
    'VIDEO_DESCRIBER_GROK_MODEL': 'Grok model for vision (e.g. grok-4-1-fast-reasoning).',
    'VIDEO_DESCRIBER_FALLBACK_ENABLED': 'Auto-fallback to the other provider if the primary fails.',
    'VIDEO_DESCRIBER_MAX_TRANSCRIPT_CHARS': 'Max transcript chars to send. Longer transcripts are compressed. Default 15000.',
}


def execute(function_name, arguments, config, plugin_settings=None):
    if function_name == 'describe_youtube_video':
        return _describe_video(arguments, config, plugin_settings)
    return f"Unknown function: {function_name}", False


def _extract_video_id(url):
    """Extract YouTube video ID from various URL formats."""
    import re
    url = url.strip()
    patterns = [
        r'(?:youtube\.com\/watch\?v=)([\w-]{11})',
        r'(?:youtu\.be\/)([\w-]{11})',
        r'(?:youtube\.com\/embed\/)([\w-]{11})',
        r'(?:youtube\.com\/shorts\/)([\w-]{11})',
        r'^([\w-]{11})$',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def _format_timestamp(seconds):
    """Convert seconds to HH:MM:SS or MM:SS format."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def _get_metadata(video_id):
    """Fetch video metadata without downloading."""
    import yt_dlp
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'socket_timeout': 20,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(
            f'https://www.youtube.com/watch?v={video_id}',
            download=False
        )
    return {
        'title': info.get('title', 'Unknown'),
        'description': info.get('description', ''),
        'duration': info.get('duration', 0),
        'duration_string': info.get('duration_string', ''),
        'channel': info.get('channel', info.get('uploader', 'Unknown')),
        'chapters': info.get('chapters') or [],
        'categories': info.get('categories', []),
        'tags': info.get('tags', [])[:15],
        'view_count': info.get('view_count', 0),
        'upload_date': info.get('upload_date', ''),
    }


def _get_transcript(video_id, max_chars=15000):
    """Fetch transcript with timestamps, compress if needed."""
    from youtube_transcript_api import YouTubeTranscriptApi
    try:
        ytt = YouTubeTranscriptApi()
        transcript = ytt.fetch(video_id, languages=('en',))
        segments = []
        for entry in transcript:
            segments.append({
                'start': entry.start,
                'duration': entry.duration,
                'text': entry.text,
            })

        full_text = ''
        for seg in segments:
            ts = _format_timestamp(seg['start'])
            full_text += f'[{ts}] {seg["text"]}\n'

        if len(full_text) <= max_chars:
            return segments, full_text

        ratio = max_chars / len(full_text)
        step = max(1, int(1 / ratio))
        sampled = segments[::step]

        compressed_text = ''
        for seg in sampled:
            ts = _format_timestamp(seg['start'])
            line = f'[{ts}] {seg["text"]}\n'
            if len(compressed_text) + len(line) > max_chars:
                break
            compressed_text += line

        return sampled, compressed_text

    except Exception:
        return [], ''


def _get_thumbnail_images(video_id):
    """Fetch YouTube auto-generated thumbnails as base64."""
    import requests
    import base64

    thumbnail_urls = [
        (f'https://i.ytimg.com/vi/{video_id}/hqdefault.jpg', 'Main thumbnail'),
        (f'https://i.ytimg.com/vi/{video_id}/1.jpg', 'Frame at ~25% of video'),
        (f'https://i.ytimg.com/vi/{video_id}/2.jpg', 'Frame at ~50% of video'),
        (f'https://i.ytimg.com/vi/{video_id}/3.jpg', 'Frame at ~75% of video'),
    ]

    images = []
    for url, label in thumbnail_urls:
        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200 and len(resp.content) > 1000:
                b64 = base64.b64encode(resp.content).decode('utf-8')
                content_type = resp.headers.get('Content-Type', 'image/jpeg')
                if 'webp' in content_type:
                    media_type = 'image/webp'
                elif 'png' in content_type:
                    media_type = 'image/png'
                else:
                    media_type = 'image/jpeg'
                images.append({
                    'b64': b64,
                    'media_type': media_type,
                    'label': label,
                })
        except Exception:
            continue

    return images


def _build_prompt_text(metadata, transcript_text, output_format):
    """Build the shared prompt text for both providers."""
    if output_format == 'narrative':
        format_instruction = (
            "Provide a flowing narrative summary of the entire video. "
            "Describe what happens visually — the setting, people, actions, "
            "colors, text overlays, graphics — and weave in what is said or heard. "
            "Write it as a coherent, vivid story that lets a blind listener "
            "experience the video fully."
        )
    else:
        format_instruction = (
            "Provide a scene-by-scene description with timestamps. "
            "For each distinct scene or topic change, include the approximate timestamp "
            "and describe what is shown visually — people, settings, actions, text on screen, "
            "graphics, colors — along with what is being said. Format each scene as:\n\n"
            "[TIMESTAMP] Visual and audio description.\n\n"
            "This is for a blind user who wants to follow along with the video in real time."
        )

    meta_text = (
        f"You are describing a YouTube video for a blind user.\n\n"
        f"=== VIDEO INFO ===\n"
        f"Title: {metadata['title']}\n"
        f"Channel: {metadata['channel']}\n"
        f"Duration: {metadata['duration_string']}\n"
    )

    if metadata['categories']:
        meta_text += f"Categories: {', '.join(metadata['categories'])}\n"

    if metadata['description']:
        desc = metadata['description'][:800]
        meta_text += f"Description: {desc}\n"

    if metadata['chapters']:
        meta_text += "\n=== CHAPTERS ===\n"
        for ch in metadata['chapters']:
            ts = _format_timestamp(ch.get('start_time', 0))
            meta_text += f"[{ts}] {ch.get('title', '')}\n"

    meta_text += f"\n=== INSTRUCTIONS ===\n{format_instruction}\n"

    if transcript_text:
        meta_text += f"\n=== TRANSCRIPT ===\n{transcript_text}\n"
    else:
        meta_text += (
            "\n=== TRANSCRIPT ===\n"
            "No transcript available. Rely more heavily on the visual frames below "
            "and the video metadata to describe the content.\n"
        )

    meta_text += "\n=== VISUAL FRAMES ===\n"
    meta_text += "Below are thumbnail frames captured from across the video timeline.\n"

    return meta_text


def _call_claude(api_key, model, prompt_text, images):
    """Call Claude Vision API. Returns (description, token_info, error)."""
    import anthropic

    content = []
    content.append({"type": "text", "text": prompt_text})

    for img in images:
        content.append({"type": "text", "text": f"\n{img['label']}:"})
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": img['media_type'],
                "data": img['b64'],
            }
        })

    content.append({
        "type": "text",
        "text": (
            "\nNow provide the complete video description. Be vivid and specific about "
            "visual details — colors, people's appearance, settings, text on screen, "
            "graphics, camera angles. A blind user should be able to picture the video."
        )
    })

    try:
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            messages=[{"role": "user", "content": content}],
        )
        description = response.content[0].text
        usage = response.usage
        if usage:
            token_info = f"Tokens — input: {usage.input_tokens}, output: {usage.output_tokens}"
        else:
            token_info = "Token usage unavailable"
        return description, token_info, None
    except Exception as e:
        return None, None, str(e)


def _call_grok(api_key, model, prompt_text, images):
    """Call Grok Vision via xAI's OpenAI-compatible API. Returns (description, token_info, error)."""
    import openai

    content = []
    content.append({"type": "text", "text": prompt_text})

    for img in images:
        content.append({"type": "text", "text": f"\n{img['label']}:"})
        content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:{img['media_type']};base64,{img['b64']}",
            }
        })

    content.append({
        "type": "text",
        "text": (
            "\nNow provide the complete video description. Be vivid and specific about "
            "visual details — colors, people's appearance, settings, text on screen, "
            "graphics, camera angles. A blind user should be able to picture the video."
        )
    })

    try:
        client = openai.OpenAI(api_key=api_key, base_url="https://api.x.ai/v1")
        response = client.chat.completions.create(
            model=model,
            max_tokens=4096,
            messages=[{"role": "user", "content": content}],
        )
        description = response.choices[0].message.content
        usage = response.usage
        if usage:
            token_info = f"Tokens — input: {usage.prompt_tokens}, output: {usage.completion_tokens}"
        else:
            token_info = "Token usage unavailable"
        return description, token_info, None
    except Exception as e:
        return None, None, str(e)


def _describe_video(arguments, config, plugin_settings):
    """Main pipeline: metadata + transcript + thumbnails + vision AI."""
    url = arguments.get('url', '')
    output_format = arguments.get('format', 'timestamps').lower().strip()
    if output_format not in ('timestamps', 'narrative'):
        output_format = 'timestamps'

    settings = plugin_settings or {}
    use_grok = settings.get('VIDEO_DESCRIBER_USE_GROK', True)
    claude_key = settings.get('VIDEO_DESCRIBER_CLAUDE_API_KEY', '')
    claude_model = settings.get('VIDEO_DESCRIBER_CLAUDE_MODEL', 'claude-sonnet-4-20250514')
    grok_key = settings.get('VIDEO_DESCRIBER_GROK_API_KEY', '')
    grok_model = settings.get('VIDEO_DESCRIBER_GROK_MODEL', 'grok-4-1-fast-reasoning')
    fallback_enabled = settings.get('VIDEO_DESCRIBER_FALLBACK_ENABLED', True)
    max_transcript = int(settings.get('VIDEO_DESCRIBER_MAX_TRANSCRIPT_CHARS', 15000))

    # Determine primary provider from toggle
    provider = 'grok' if use_grok else 'claude'

    # Validate we have at least one provider configured
    if not claude_key and not grok_key:
        return (
            "No API keys configured. Please set at least one provider key in "
            "Settings > Video Describer (Claude and/or Grok)."
        ), False

    # If selected provider has no key, swap to the one that does
    if provider == 'claude' and not claude_key:
        if grok_key:
            provider = 'grok'
        else:
            return "Claude selected but no API key set. Configure it in Settings > Video Describer.", False

    if provider == 'grok' and not grok_key:
        if claude_key:
            provider = 'claude'
        else:
            return "Grok selected but no API key set. Configure it in Settings > Video Describer.", False

    # Step 1: Extract video ID
    video_id = _extract_video_id(url)
    if not video_id:
        return f"Could not extract a YouTube video ID from: {url}", False

    # Step 2: Get metadata (no download)
    try:
        metadata = _get_metadata(video_id)
    except Exception as e:
        return f"Failed to fetch video metadata: {e}", False

    # Step 3: Get transcript
    transcript_segments, transcript_text = _get_transcript(video_id, max_chars=max_transcript)
    transcript_status = f"{len(transcript_segments)} segments" if transcript_segments else "unavailable"

    # Step 4: Get thumbnail images
    images = _get_thumbnail_images(video_id)
    if not images:
        return "Could not fetch any thumbnail images for this video.", False

    # Step 5: Build prompt text (shared between providers)
    prompt_text = _build_prompt_text(metadata, transcript_text, output_format)

    # Step 6: Call primary provider, fallback if enabled
    primary = provider
    fallback = 'grok' if provider == 'claude' else 'claude'
    used_provider = primary
    fallback_note = ''

    if primary == 'claude':
        description, token_info, error = _call_claude(claude_key, claude_model, prompt_text, images)
    else:
        description, token_info, error = _call_grok(grok_key, grok_model, prompt_text, images)

    # If primary failed, try fallback
    if error and fallback_enabled:
        fallback_key = grok_key if fallback == 'grok' else claude_key
        if fallback_key:
            fallback_note = f"Primary ({primary}) failed: {error}. Fell back to {fallback}.\n"
            used_provider = fallback
            if fallback == 'claude':
                description, token_info, error = _call_claude(claude_key, claude_model, prompt_text, images)
            else:
                description, token_info, error = _call_grok(grok_key, grok_model, prompt_text, images)

    if error:
        return f"Vision analysis failed: {error}", False

    header = (
        f"Video Description: {metadata['title']}\n"
        f"Channel: {metadata['channel']} | Duration: {metadata['duration_string']}\n"
        f"Provider: {used_provider} | Format: {output_format} | "
        f"Images: {len(images)} | Transcript: {transcript_status}\n"
        f"{token_info}\n"
    )
    if fallback_note:
        header += fallback_note
    header += f"{'=' * 60}\n\n"

    return header + description, True

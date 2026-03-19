# Video Describer Plugin for Sapphire

Describe YouTube videos for accessibility purposes. Uses AI vision models to analyze video thumbnails, transcript, and metadata to generate rich visual descriptions that let blind or visually impaired users experience video content.

## Features

- **Two output formats**: Scene-by-scene timestamps or flowing narrative summary
- **Multi-provider**: Supports both Claude (Anthropic) and Grok (xAI) vision models
- **Automatic fallback**: If your primary provider fails, falls back to the other
- **Transcript-aware**: Combines visual frame analysis with video transcript for accurate descriptions
- **No video download**: Uses YouTube thumbnails and metadata only — fast and lightweight

## Setup

1. Install the plugin from the Sapphire Store or copy to `user/plugins/video-describer/`
2. Enable the plugin in **Settings > Plugins**
3. Configure at least one API key in the plugin settings:
   - **Grok (default)**: Get an API key at [console.x.ai](https://console.x.ai)
   - **Claude**: Get an API key at [console.anthropic.com](https://console.anthropic.com)
4. Add `describe_youtube_video` to your active toolset

## Usage

Ask Sapphire to describe any YouTube video:

- *"Describe this video: https://www.youtube.com/watch?v=VIDEO_ID"*
- *"Summarize this YouTube video as a narrative: https://youtu.be/VIDEO_ID"*

### Output Formats

- **timestamps** (default): Scene-by-scene descriptions with approximate timestamps, designed for following along in real time
- **narrative**: A flowing summary that tells the story of the video as a coherent description

## Settings

| Setting | Default | Description |
|---------|---------|-------------|
| Use Grok as Primary | On | Toggle between Grok and Claude as the primary vision provider |
| Claude API Key | — | Your Anthropic API key |
| Claude Model | claude-sonnet-4-20250514 | Claude model to use for vision |
| Grok API Key | — | Your xAI API key |
| Grok Model | grok-4-1-fast-reasoning | Grok model to use for vision |
| Auto-Fallback | On | Automatically try the other provider if the primary fails |
| Max Transcript Characters | 15000 | Longer transcripts are compressed to fit this limit |

## Requirements

- Sapphire 2.2+
- At least one API key (Claude or Grok)
- Python packages: `yt-dlp`, `youtube-transcript-api`, `requests` (included with Sapphire)
- Internet connection

## How It Works

1. Extracts the YouTube video ID from the URL
2. Fetches video metadata (title, channel, duration, chapters, tags) via yt-dlp
3. Fetches the video transcript with timestamps
4. Downloads 4 thumbnail frames from across the video timeline (0%, 25%, 50%, 75%)
5. Sends everything to the selected AI vision model
6. Returns a structured description optimized for accessibility

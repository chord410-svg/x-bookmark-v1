"""X 書籤工具 — 常數配置"""

# ── 匯入設定 ──
IMPORT_PAGE_DELAY_MIN = 2.0
IMPORT_PAGE_DELAY_MAX = 3.5
IMPORT_RATE_LIMIT_WAIT = 60
IMPORT_MAX_RETRIES = 3
IMPORT_CONSECUTIVE_DUP_LIMIT = 3  # 連續幾頁全重複才停止

# ── 連結抓取 ──
FETCH_RETRY_MAX = 3
FETCH_RETRY_BASE_DELAY = 2.0  # 指數退避基底秒數
FETCH_TIMEOUT = 15.0
FETCH_BATCH_DELAY = 0.5  # 批次間延遲秒數
FETCH_MAX_CONTENT_LENGTH = 10000  # 文章最長字數

# ── AI 摘要 ──
AI_MODEL = "sonnet"
AI_BATCH_SIZE = 10
AI_TIMEOUT_SINGLE = 30
AI_TIMEOUT_BATCH = 60
AI_MAX_INPUT_LENGTH = 5000  # 送給 AI 的最大輸入長度
AI_SUMMARY_MAX_LENGTH = 60
AI_MAX_TAGS = 5

# ── 標籤顏色池 ──
TAG_COLORS = [
    "#4a90d9", "#a8e6cf", "#ffd6a5", "#ffa5a5",
    "#c4b5fd", "#f9a8d4", "#fdba74", "#67e8f9",
    "#86efac", "#fca5a5", "#a5b4fc", "#fde68a",
]

# ── X API ──
X_BEARER_TOKEN = (
    "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs"
    "%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
)

X_BOOKMARKS_FEATURES = {
    "rweb_video_screen_enabled": False,
    "profile_label_improvements_pcf_label_in_post_enabled": True,
    "responsive_web_graphql_timeline_navigation_enabled": True,
    "responsive_web_graphql_skip_user_profile_image_extensions_enabled": False,
    "communities_web_enable_tweet_community_results_fetch": True,
    "c9s_tweet_anatomy_moderator_badge_enabled": True,
    "articles_preview_enabled": True,
    "responsive_web_edit_tweet_api_enabled": True,
    "graphql_is_translatable_rweb_tweet_is_translatable_enabled": True,
    "view_counts_everywhere_api_enabled": True,
    "longform_notetweets_consumption_enabled": True,
    "responsive_web_twitter_article_tweet_consumption_enabled": True,
    "content_disclosure_indicator_enabled": True,
    "content_disclosure_ai_generated_indicator_enabled": True,
    "freedom_of_speech_not_reach_fetch_enabled": True,
    "standardized_nudges_misinfo": True,
    "tweet_with_visibility_results_prefer_gql_limited_actions_policy_enabled": True,
    "longform_notetweets_rich_text_read_enabled": True,
    "longform_notetweets_inline_media_enabled": False,
    "responsive_web_enhance_cards_enabled": False,
}

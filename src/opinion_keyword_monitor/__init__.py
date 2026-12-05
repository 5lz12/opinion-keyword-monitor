"""舆情关键词监测：公开 RSS 抓取、关键词命中统计与每日报告。"""

from .models import DailyWatch, FeedItem, ItemMatch, KeywordSpec, KeywordStat

__all__ = ["DailyWatch", "FeedItem", "ItemMatch", "KeywordSpec", "KeywordStat"]
__version__ = "0.1.0"

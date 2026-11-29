from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from .. import config

@dataclass
class PlatformAdapterInfo:
    platform: str
    display_name: str
    api_configured: bool
    submission_mode: str  # OFFICIAL_API | MANUAL_OFFICIAL_CHANNEL
    official_portal_url: str
    supported_categories: list[str]
    api_env_var: str
    notes: str

class BasePlatformAdapter:
    platform: str = ''
    display_name: str = ''
    official_portal_url: str = ''
    api_env_var: str = ''
    supported_categories: list[str] = []

    def is_api_configured(self) -> bool:
        return bool(getattr(config, self.api_env_var, ''))

    def info(self) -> PlatformAdapterInfo:
        configured = self.is_api_configured()
        return PlatformAdapterInfo(
            platform=self.platform,
            display_name=self.display_name,
            api_configured=configured,
            submission_mode='OFFICIAL_API' if configured else 'MANUAL_OFFICIAL_CHANNEL',
            official_portal_url=self.official_portal_url,
            supported_categories=self.supported_categories,
            api_env_var=self.api_env_var,
            notes=(
                'Authorized API token configured. Automated dispatch still requires independent human approval and never fabricates outcomes.'
                if configured else
                'No authorized API credential configured. Use manual official reporting portal and record the official reference number.'
            ),
        )

    def prepare_submission_package(self, report_dict: dict[str, Any], evidence_hashes: list[dict[str, str]]) -> dict[str, Any]:
        info = self.info()
        return {
            'platform': self.platform,
            'submission_mode': info.submission_mode,
            'official_portal_url': self.official_portal_url,
            'report_id': report_dict['id'],
            'case_id': report_dict['case_id'],
            'report_category': report_dict['report_category'],
            'policy_category': report_dict['policy_category'],
            'account_url': report_dict['account_url'],
            'content_url': report_dict['content_url'],
            'evidence_integrity_references': evidence_hashes,
            'anti_abuse_controls': {
                'single_official_submission_only': True,
                'mass_reporting_prohibited': True,
                'fabricated_outcomes_prohibited': True,
            },
            'next_steps': (
                f'Submit through {self.official_portal_url}, record the official ticket/reference number, '
                'and transition status to SUBMITTED. Do not mark enforcement outcomes without verifiable evidence.'
            ),
        }

class MetaAdapter(BasePlatformAdapter):
    platform = 'Meta'
    display_name = 'Meta (Cross-Platform Trust & Safety)'
    official_portal_url = 'https://www.facebook.com/help/contact/'
    api_env_var = 'META_API_TOKEN'
    supported_categories = ['Impersonation', 'Violence & Incitement', 'Harassment & Bullying', 'Fraud & Scams', 'Privacy Violation', 'Extortion']

class FacebookAdapter(BasePlatformAdapter):
    platform = 'Facebook'
    display_name = 'Facebook'
    official_portal_url = 'https://www.facebook.com/help/contact/295309487309948'
    api_env_var = 'META_API_TOKEN'
    supported_categories = ['Impersonation', 'Credible Threat', 'Harassment', 'Doxxing / Privacy', 'Fraud', 'Extortion']

class InstagramAdapter(BasePlatformAdapter):
    platform = 'Instagram'
    display_name = 'Instagram'
    official_portal_url = 'https://help.instagram.com/contact/636276399721841'
    api_env_var = 'META_API_TOKEN'
    supported_categories = ['Impersonation', 'Harassment', 'Threats', 'Private Information', 'Scam / Fraud', 'Extortion']

class XAdapter(BasePlatformAdapter):
    platform = 'X'
    display_name = 'X (formerly Twitter)'
    official_portal_url = 'https://help.x.com/en/forms/safety-and-sensitive-content'
    api_env_var = 'X_API_BEARER_TOKEN'
    supported_categories = ['Violent Threats', 'Impersonation', 'Private Information', 'Abusive Behavior', 'Platform Manipulation']

class TikTokAdapter(BasePlatformAdapter):
    platform = 'TikTok'
    display_name = 'TikTok'
    official_portal_url = 'https://www.tiktok.com/legal/report/feedback'
    api_env_var = 'TIKTOK_API_TOKEN'
    supported_categories = ['Impersonation', 'Threats & Violence', 'Harassment', 'Doxxing', 'Frauds & Scams']

class YouTubeAdapter(BasePlatformAdapter):
    platform = 'YouTube'
    display_name = 'YouTube'
    official_portal_url = 'https://support.google.com/youtube/answer/2802027'
    api_env_var = 'YOUTUBE_API_KEY'
    supported_categories = ['Impersonation', 'Harassment & Cyberbullying', 'Violent Threats', 'Privacy Complaint', 'Scams & Deceptive Practices']

ADAPTER_REGISTRY: dict[str, BasePlatformAdapter] = {
    'meta': MetaAdapter(),
    'facebook': FacebookAdapter(),
    'instagram': InstagramAdapter(),
    'x': XAdapter(),
    'tiktok': TikTokAdapter(),
    'youtube': YouTubeAdapter(),
}

def get_platform_adapter(platform: str) -> BasePlatformAdapter:
    key = (platform or '').strip().lower()
    if key in ADAPTER_REGISTRY:
        return ADAPTER_REGISTRY[key]
    fallback = BasePlatformAdapter()
    fallback.platform = platform
    fallback.display_name = platform
    fallback.official_portal_url = 'Manual Official Channel'
    fallback.api_env_var = 'UNCONFIGURED_PLATFORM_TOKEN'
    fallback.supported_categories = ['Policy Violation', 'Impersonation', 'Threat', 'Harassment']
    return fallback

def list_all_adapters() -> list[dict[str, Any]]:
    return [adapter.info().__dict__ for adapter in ADAPTER_REGISTRY.values()]

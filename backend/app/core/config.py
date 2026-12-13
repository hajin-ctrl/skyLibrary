"""Development-only settings. No production enablement in TASK-06."""
from functools import lru_cache
from pathlib import Path
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', env_file_encoding='utf-8', extra='ignore')
    app_env: str = 'development'
    database_url: SecretStr = SecretStr('')
    redis_url: SecretStr = SecretStr('')
    celery_broker_url: SecretStr = SecretStr('')
    jwt_secret_key: SecretStr = SecretStr('')
    ollama_base_url: str = 'http://127.0.0.1:11434'
    llm_model: str = 'qwen2.5:7b'
    embedding_model: str = 'bge-m3'
    rag_embedding_digest: str = ''
    ai_llm_digest: str = ''
    enable_integrations_test: bool = False
    live_reviewed_providers: str = ''
    live_daily_request_limit: int = 1000
    live_mapping_path: str = ''
    live_mapping_sha256: str = ''
    aed_api_key: SecretStr = SecretStr('')
    shelter_api_key: SecretStr = SecretStr('')
    disaster_api_key: SecretStr = SecretStr('')
    airkorea_station_api_key: SecretStr = SecretStr('')
    airkorea_api_key: SecretStr = SecretStr('')
    airkorea_alert_api_key: SecretStr = SecretStr('')
    map_server_api_key: SecretStr = SecretStr('')
    enable_external_geocoder_test: bool = False
    enable_live_refresh: bool = False
    enable_ai_test: bool = False
    enable_emergency_test: bool = False
    emergency_signing_key_id: str = ""
    emergency_public_key_b64: str = ""
    enable_account_registration: bool = False
    enable_ai_chat: bool = False
    enable_public_content: bool = False
    enable_content_schedule: bool = False

    enable_fcm_validation_test: bool = False
    fcm_test_project: str = ""
    fcm_test_token_sha256: str = ""
    enable_synthetic_purge_test: bool = False
    enable_privacy_test: bool = False
    privacy_test_policy_id: str = ""
    enable_release_test: bool = False
    release_test_evidence_dir: str = ""
    release_test_approval_public_key: str = ""
    release_test_origin: str = ""
    enable_admin_recovery_test: bool = False
    enable_admin_test: bool = False
    enable_admin_schedule_test: bool = False
    admin_schedule_actor_id: str = ""
    enable_rag_reindex_schedule_test: bool = False
    rag_reindex_model_id: str = ""
    enable_learning_test: bool = False
    enable_auth_test: bool = False
    auth_test_email_allowlist: str = ''
    auth_test_policy_ids: str = ''
    auth_crypto_key: SecretStr = SecretStr('')
    smtp_host: str = ''
    smtp_port: int = 587
    smtp_username: str = ''
    smtp_password: SecretStr = SecretStr('')
    smtp_from: str = ''
    smtp_tls_mode: str = 'starttls'

    def assert_development(self) -> None:
        if self.app_env != 'development' or any((self.enable_account_registration, self.enable_ai_chat, self.enable_public_content, self.enable_content_schedule)):
            raise RuntimeError('SkyLibrary is development-only; service feature flags must remain disabled.')

@lru_cache
def get_settings() -> Settings:
    return Settings()

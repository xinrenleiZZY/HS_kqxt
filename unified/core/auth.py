"""统一版登录认证。

账号通过部署平台的环境变量或 Streamlit secrets 配置：
- ``APP_USERNAME``：登录用户名，默认 ``admin``
- ``APP_PASSWORD``：明文密码；或 ``APP_PASSWORD_HASH``：pbkdf2_sha256 哈希

默认不允许使用演示密码：未配置密码时会拒绝登录并提示配置方法。
仅本地试用时，可以设置 ``ALLOW_DEFAULT_LOGIN=1`` 临时启用演示账号
``admin / admin123``。生产环境务必配置正式密码。
"""
from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import Optional

import streamlit as st

DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin123"
PBKDF2_ITERATIONS = 200_000


class AuthConfigError(RuntimeError):
    """读取登录配置失败。"""


@dataclass(frozen=True)
class AuthConfig:
    username: str
    password_hash: Optional[str]
    password_plain: Optional[str]
    using_default: bool
    error: Optional[str] = None


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """生成 ``pbkdf2_sha256$迭代次数$盐$哈希`` 格式的密码哈希。"""
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """校验 pbkdf2_sha256 格式的密码哈希。"""
    try:
        algorithm, iterations, salt_hex, hash_hex = encoded.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, TypeError):
        return False


def _is_missing_secret_error(exc: Exception) -> bool:
    """只把「没有 secrets 来源」当作未配置；其他 secrets 错误向上抛。"""
    return (
        exc.__class__.__name__ == "StreamlitSecretNotFoundError"
        or isinstance(exc, FileNotFoundError)
    )


def _read_secret(name: str) -> Optional[str]:
    """兼容顶层 secrets、[auth] 分节，以及没有 secrets.toml 的本地环境。"""
    try:
        secrets = st.secrets
        if name in secrets:
            return str(secrets[name])
        try:
            section = secrets.get("auth")
        except Exception:
            section = None
        if section and name in section:
            return str(section[name])
    except Exception as exc:
        if _is_missing_secret_error(exc):
            return None
        raise AuthConfigError(f"读取 Streamlit secrets 失败：{exc}") from exc
    return None


def _setting(name: str) -> Optional[str]:
    value = os.getenv(name)
    if value:
        return value
    return _read_secret(name)


def get_auth_config() -> AuthConfig:
    try:
        username = (_setting("APP_USERNAME") or DEFAULT_USERNAME).strip() or DEFAULT_USERNAME
        password_hash = _setting("APP_PASSWORD_HASH")
        password_plain = _setting("APP_PASSWORD")
        allow_default = (_setting("ALLOW_DEFAULT_LOGIN") or "").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
    except AuthConfigError as exc:
        return AuthConfig(DEFAULT_USERNAME, None, None, False, str(exc))

    error: Optional[str] = None
    using_default = False
    if password_hash:
        if not password_hash.startswith("pbkdf2_sha256$"):
            error = "APP_PASSWORD_HASH 格式无效，应为 pbkdf2_sha256$迭代次数$盐$哈希。"
    elif not password_plain:
        if allow_default:
            password_plain = DEFAULT_PASSWORD
            using_default = True
        else:
            error = (
                "未配置登录密码。请在部署平台设置 APP_PASSWORD 或 APP_PASSWORD_HASH；"
                "仅本地试用可设置 ALLOW_DEFAULT_LOGIN=1 使用演示账号 admin/admin123。"
            )

    return AuthConfig(
        username=username,
        password_hash=password_hash,
        password_plain=password_plain,
        using_default=using_default,
        error=error,
    )


def authenticate(username: str, password: str) -> bool:
    config = get_auth_config()
    if config.error:
        return False
    if not hmac.compare_digest(
        username.encode("utf-8"), config.username.encode("utf-8")
    ):
        return False
    if config.password_hash:
        return verify_password(password, config.password_hash)
    return hmac.compare_digest(
        password.encode("utf-8"), (config.password_plain or "").encode("utf-8")
    )


def _render_login_form(config: AuthConfig) -> None:
    st.markdown("## 考勤数据系统")
    if config.error:
        st.error(config.error)
        return

    st.caption("请先登录，再使用数据预处理和考勤统计功能。")
    if config.using_default:
        st.warning(
            "当前使用本地演示账号（ALLOW_DEFAULT_LOGIN 已开启），请勿用于公网部署。"
        )

    _, form_col, _ = st.columns([1, 1.4, 1])
    with form_col:
        with st.form("unified_login_form"):
            username = st.text_input("用户名", placeholder="请输入用户名")
            password = st.text_input("密码", type="password", placeholder="请输入密码")
            submitted = st.form_submit_button("登录", type="primary")
        if submitted:
            username = username.strip()
            if authenticate(username, password):
                st.session_state["authenticated"] = True
                st.session_state["username"] = username
                st.rerun()
            else:
                st.error("用户名或密码错误")


def require_login() -> None:
    """页面入口调用：未登录时展示登录表单并停止执行；登录后在侧边栏显示账号。"""
    if not st.session_state.get("authenticated"):
        config = get_auth_config()
        if config.error:
            st.markdown("## 考勤数据系统")
            st.error(config.error)
            st.stop()
        _render_login_form(config)
        st.stop()

    with st.sidebar:
        st.markdown(f"**当前用户：** {st.session_state.get('username', '')}")
        if st.button("退出登录", key="unified_logout_button", use_container_width=True):
            # 保留按钮自身的 key：在当前 run 中已实例化的 widget 状态不能再被删除。
            for key in list(st.session_state.keys()):
                if key != "unified_logout_button":
                    st.session_state.pop(key, None)
            st.rerun()

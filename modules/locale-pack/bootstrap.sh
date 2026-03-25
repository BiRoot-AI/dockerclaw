#!/usr/bin/env bash

dockerclaw_locale_pack_bootstrap() {
  export LANG="${OPENCLAW_LOCALE:-${LANG:-zh_CN.UTF-8}}"
  export LANGUAGE="${OPENCLAW_LANGUAGE:-${LANGUAGE:-zh_CN:zh}}"
  export LC_ALL="${OPENCLAW_LC_ALL:-${LC_ALL:-${LANG}}}"
  export LC_MESSAGES="${OPENCLAW_LC_MESSAGES:-${LC_MESSAGES:-${LANG}}}"
  export TZ="${OPENCLAW_LOCALE_TIMEZONE:-${TZ:-UTC}}"

  cat > /workspace/.openclaw/locale.json <<EOF
{
  "agent": "${AGENT_NAME}",
  "status": "active",
  "lang": "${LANG}",
  "language": "${LANGUAGE}",
  "lc_all": "${LC_ALL}",
  "lc_messages": "${LC_MESSAGES}",
  "timezone": "${TZ}",
  "fonts_profile": "${OPENCLAW_FONTS_PROFILE:-cjk}"
}
EOF
}

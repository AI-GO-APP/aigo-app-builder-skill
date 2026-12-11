# GoTrue（Supabase Auth 伺服器）Hosted App 範本。
# 版本固定。升級前先確認：新增的 migration 有沒有參照特定角色，
# 以及 start.sh 步驟 3 的 16 張表清單是否仍對。
FROM public.ecr.aws/supabase/gotrue:v2.197.0

USER root
RUN apk add --no-cache postgresql-client
COPY start.sh /usr/local/bin/aigo-gotrue-start
RUN chmod 0755 /usr/local/bin/aigo-gotrue-start
USER supabase

# 金鑰（GOTRUE_JWT_KEYS 等）只從環境變數讀，不寫進映像。
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/aigo-gotrue-start"]

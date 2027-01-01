-- shmsa: تشغيل GitHub Actions كل 30 دقيقة من Supabase (pg_cron + pg_net)
-- المتطلب: سر GitHub بصلاحية Actions (workflow dispatch) محفوظ في Vault باسم github_actions_token
-- لا تضع التوكن داخل هذا الملف أبدًا.

select cron.unschedule('shmsa-every-30-min')
where exists (select 1 from cron.job where jobname = 'shmsa-every-30-min');

select cron.schedule(
  'shmsa-every-30-min',
  '*/30 * * * *',
  $$
  select net.http_post(
    url := 'https://api.github.com/repos/ben20022kk-dev/shmsa/actions/workflows/run.yml/dispatches',
    headers := jsonb_build_object(
      'Accept', 'application/vnd.github+json',
      'Authorization', 'Bearer ' || coalesce((select decrypted_secret from vault.decrypted_secrets where name = 'github_actions_token' limit 1), ''),
      'X-GitHub-Api-Version', '2022-11-28',
      'Content-Type', 'application/json'
    ),
    body := jsonb_build_object('ref', 'main'),
    timeout_milliseconds := 30000
  );
  $$
);

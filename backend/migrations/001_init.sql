-- Danhfolio: lược đồ ban đầu.
-- Backend kết nối trực tiếp bằng vai trò postgres (bỏ qua RLS).
-- Bật RLS và KHÔNG tạo policy nào, đồng thời thu quyền anon/authenticated:
-- khóa publishable công khai của Supabase không đọc/ghi được bảng nào.

create table public.app_users (
  id text primary key,
  username text not null unique check (username = lower(username)),
  password_hash text not null,
  created_at timestamptz not null default now()
);

create table public.profiles (
  id text primary key,
  owner_id text not null unique,  -- mỗi người một hồ sơ
  revision integer not null default 0,
  fields jsonb not null default '{}'::jsonb,  -- bản nháp: {khóa: {value, source_ids, verification}}
  publication jsonb,  -- ảnh chụp đã chia sẻ (chủ hồ sơ có thể xem lại khi đang tắt)
  share_id text unique,  -- cố định sau lần chia sẻ đầu tiên
  sharing_enabled boolean not null default false,
  updated_at timestamptz not null default now(),
  check (not sharing_enabled or publication is not null)
);

create table public.organizations (
  id text primary key,
  name text not null,
  invite_code text unique,
  admin_ids text[] not null default '{}',
  member_ids text[] not null default '{}',
  pending_ids text[] not null default '{}'
);

alter table public.app_users enable row level security;
alter table public.profiles enable row level security;
alter table public.organizations enable row level security;

revoke all on public.app_users, public.profiles, public.organizations from anon, authenticated;

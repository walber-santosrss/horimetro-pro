-- =====================================================================
-- HorímetroPro — Blindagem de Banco de Dados, RLS, Rotas e Força Bruta
-- Execute este script no SQL Editor do seu painel Supabase.
-- =====================================================================

-- 1. Ativar extensão pgcrypto para hash seguro de senhas de operadores
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 2. Ativar Row Level Security (RLS) em TODAS as tabelas
ALTER TABLE IF EXISTS public.maquinas ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.lancamentos ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.operadores ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.banners ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.modelos_maquinas ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.config_app ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS public.comunicados ENABLE ROW LEVEL SECURITY;

-- 3. Políticas de isolamento por dono (bloqueia leitura/escrita de terceiros)
-- Máquinas
DROP POLICY IF EXISTS "maquinas_owner_all" ON public.maquinas;
CREATE POLICY "maquinas_owner_all" ON public.maquinas
  FOR ALL TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- Lançamentos de Horímetro
DROP POLICY IF EXISTS "lancamentos_owner_all" ON public.lancamentos;
CREATE POLICY "lancamentos_owner_all" ON public.lancamentos
  FOR ALL TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- Operadores (somente o gerente dono pode ler/editar sua equipe)
DROP POLICY IF EXISTS "operadores_gerente_all" ON public.operadores;
CREATE POLICY "operadores_gerente_all" ON public.operadores
  FOR ALL TO authenticated
  USING (auth.uid() = gerente_id)
  WITH CHECK (auth.uid() = gerente_id);

-- 4. Tabelas públicas de leitura / escrita exclusiva do Administrador
-- Banners
DROP POLICY IF EXISTS "banners_public_read" ON public.banners;
CREATE POLICY "banners_public_read" ON public.banners
  FOR SELECT TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "banners_admin_write" ON public.banners;
CREATE POLICY "banners_admin_write" ON public.banners
  FOR ALL TO authenticated
  USING ((auth.jwt() ->> 'email') = 'srwalber047@gmail.com')
  WITH CHECK ((auth.jwt() ->> 'email') = 'srwalber047@gmail.com');

-- Modelos de Máquinas
DROP POLICY IF EXISTS "modelos_public_read" ON public.modelos_maquinas;
CREATE POLICY "modelos_public_read" ON public.modelos_maquinas
  FOR SELECT TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "modelos_admin_write" ON public.modelos_maquinas;
CREATE POLICY "modelos_admin_write" ON public.modelos_maquinas
  FOR ALL TO authenticated
  USING ((auth.jwt() ->> 'email') = 'srwalber047@gmail.com')
  WITH CHECK ((auth.jwt() ->> 'email') = 'srwalber047@gmail.com');

-- Configurações do App
DROP POLICY IF EXISTS "config_public_read" ON public.config_app;
CREATE POLICY "config_public_read" ON public.config_app
  FOR SELECT TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "config_admin_write" ON public.config_app;
CREATE POLICY "config_admin_write" ON public.config_app
  FOR ALL TO authenticated
  USING ((auth.jwt() ->> 'email') = 'srwalber047@gmail.com')
  WITH CHECK ((auth.jwt() ->> 'email') = 'srwalber047@gmail.com');

-- Comunicados
DROP POLICY IF EXISTS "comunicados_public_read" ON public.comunicados;
CREATE POLICY "comunicados_public_read" ON public.comunicados
  FOR SELECT TO anon, authenticated USING (true);
DROP POLICY IF EXISTS "comunicados_admin_write" ON public.comunicados;
CREATE POLICY "comunicados_admin_write" ON public.comunicados
  FOR ALL TO authenticated
  USING ((auth.jwt() ->> 'email') = 'srwalber047@gmail.com')
  WITH CHECK ((auth.jwt() ->> 'email') = 'srwalber047@gmail.com');

-- 5. Tabela de controle de força bruta no servidor (máx. 5 tentativas por minuto)
CREATE TABLE IF NOT EXISTS public.auth_rate_limits (
  login_key text PRIMARY KEY,
  attempts integer NOT NULL DEFAULT 0,
  window_start timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE public.auth_rate_limits ENABLE ROW LEVEL SECURITY;

-- 6. Função segura de autenticação de operador (com hash bcrypt + bloqueio de 5/min)
CREATE OR REPLACE FUNCTION public.autenticar_operador(p_login text, p_senha text)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
  v_key text := lower(trim(p_login));
  v_rl record;
  v_op record;
  v_valid boolean := false;
BEGIN
  SELECT * INTO v_rl FROM public.auth_rate_limits WHERE login_key = v_key;
  IF FOUND AND v_rl.window_start > (now() - interval '1 minute') AND v_rl.attempts >= 5 THEN
    RAISE EXCEPTION 'Muitas tentativas. Aguarde 1 minuto.';
  END IF;

  SELECT id, nome, login, senha, gerente_id, ativo
    INTO v_op
    FROM public.operadores
   WHERE lower(login) = v_key
   LIMIT 1;

  IF FOUND AND coalesce(v_op.ativo, true) THEN
    IF v_op.senha LIKE '$2%' THEN
      v_valid := (v_op.senha = crypt(p_senha, v_op.senha));
    ELSE
      v_valid := (v_op.senha = p_senha);
    END IF;
  END IF;

  IF NOT v_valid THEN
    INSERT INTO public.auth_rate_limits (login_key, attempts, window_start)
    VALUES (v_key, 1, now())
    ON CONFLICT (login_key) DO UPDATE
      SET attempts = CASE
        WHEN public.auth_rate_limits.window_start <= (now() - interval '1 minute') THEN 1
        ELSE public.auth_rate_limits.attempts + 1
      END,
      window_start = CASE
        WHEN public.auth_rate_limits.window_start <= (now() - interval '1 minute') THEN now()
        ELSE public.auth_rate_limits.window_start
      END;
    RETURN NULL;
  END IF;

  DELETE FROM public.auth_rate_limits WHERE login_key = v_key;
  RETURN jsonb_build_object(
    'id', v_op.id,
    'nome', v_op.nome,
    'login', v_op.login,
    'gerente_id', v_op.gerente_id
  );
END;
$$;

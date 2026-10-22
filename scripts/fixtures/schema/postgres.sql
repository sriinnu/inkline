-- pg_dump style schema for an ordering service
SET statement_timeout = 0;
SELECT pg_catalog.set_config('search_path', '', false);
\connect shop

CREATE TYPE public.order_status AS ENUM ('new', 'paid', 'shipped');

CREATE TABLE public.organizations (
    id bigint NOT NULL,
    name text NOT NULL DEFAULT 'canary-pg-default-71aa',
    CONSTRAINT organizations_pkey PRIMARY KEY (id)
);

CREATE TABLE IF NOT EXISTS public.users (
    id bigserial PRIMARY KEY,
    org_id bigint NOT NULL REFERENCES public.organizations (id) ON DELETE CASCADE,
    email varchar(320) NOT NULL UNIQUE,
    manager_id bigint REFERENCES public.users (id),
    created_at timestamp with time zone DEFAULT now(),
    CHECK (email <> 'canary-pg-check-0b19')
);

CREATE TABLE public.orders (
    id bigint GENERATED ALWAYS AS IDENTITY,
    user_id bigint,
    status public.order_status NOT NULL DEFAULT 'new',
    total numeric(12, 2),
    product_id integer,
    PRIMARY KEY (id)
);

CREATE TABLE public.products (
    id integer PRIMARY KEY,
    sku text
);

CREATE TABLE billing.invoices (
    id uuid PRIMARY KEY,
    order_id bigint NOT NULL,
    UNIQUE (order_id)
);

COMMENT ON TABLE public.orders IS 'canary-pg-comment-3f02';

CREATE FUNCTION public.touch() RETURNS trigger AS $body$
BEGIN
  -- ; a semicolon inside a dollar body
  NEW.updated_at := now(); RETURN NEW;
END;
$body$ LANGUAGE plpgsql;

ALTER TABLE ONLY public.orders
    ADD CONSTRAINT orders_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE SET NULL;

ALTER TABLE ONLY billing.invoices
    ADD CONSTRAINT invoices_order_fk FOREIGN KEY (order_id) REFERENCES public.orders(id);

ALTER TABLE public.orders ADD COLUMN coupon_code text;
ALTER TABLE public.orders RENAME COLUMN coupon_code TO promo_code;

CREATE INDEX orders_user_idx ON public.orders (user_id);

COPY public.organizations (id, name) FROM stdin;
1	canary-pg-copy-row-9e44
\.

INSERT INTO public.users (id, org_id, email) VALUES (1, 1, 'canary-pg-insert-5d7c');

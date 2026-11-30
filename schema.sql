CREATE TABLE customer (
  customer_id NUMBER(12) PRIMARY KEY,
  registered_at TIMESTAMP NOT NULL,
  birth_date DATE,
  city VARCHAR2(80),
  region_code VARCHAR2(20),
  customer_segment VARCHAR2(20) NOT NULL,
  marketing_consent CHAR(1) NOT NULL,
  account_status VARCHAR2(16) NOT NULL,
  email VARCHAR2(254) NOT NULL UNIQUE,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_customer_segment CHECK (customer_segment IN ('STANDARD','VIP')),
  CONSTRAINT ck_customer_consent CHECK (marketing_consent IN ('Y','N')),
  CONSTRAINT ck_customer_status CHECK (account_status IN ('ACTIVE','SUSPENDED','CLOSED')),
  CONSTRAINT ck_customer_dates CHECK (updated_at >= registered_at)
);

CREATE TABLE store (
  store_id NUMBER(10) PRIMARY KEY,
  store_code VARCHAR2(20) NOT NULL UNIQUE,
  city VARCHAR2(80) NOT NULL,
  region_code VARCHAR2(20) NOT NULL,
  store_format VARCHAR2(20) NOT NULL,
  floor_area_m2 NUMBER(8,2),
  opened_on DATE NOT NULL,
  is_active CHAR(1) NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_store_format CHECK (store_format IN ('MALL','STREET','OUTLET','FLAGSHIP')),
  CONSTRAINT ck_store_active CHECK (is_active IN ('Y','N')),
  CONSTRAINT ck_store_area CHECK (floor_area_m2 > 0)
);

CREATE TABLE product (
  product_id NUMBER(12) PRIMARY KEY,
  sku VARCHAR2(32) NOT NULL UNIQUE,
  product_name VARCHAR2(160) NOT NULL,
  category VARCHAR2(60) NOT NULL,
  brand VARCHAR2(80),
  product_size VARCHAR2(12) NOT NULL,
  color VARCHAR2(40) NOT NULL,
  material VARCHAR2(80),
  collection_name VARCHAR2(60) NOT NULL,
  target_gender VARCHAR2(16),
  list_price NUMBER(10,2) NOT NULL,
  unit_cost NUMBER(10,2),
  introduced_on DATE NOT NULL,
  product_status VARCHAR2(16) NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_product_price CHECK (list_price > 0 AND (unit_cost IS NULL OR (unit_cost >= 0 AND unit_cost <= list_price))),
  CONSTRAINT ck_product_status CHECK (product_status IN ('ACTIVE','DISCONTINUED','OUT_OF_SEASON')),
  CONSTRAINT ck_product_gender CHECK (target_gender IN ('WOMEN','MEN','KIDS','UNISEX'))
);

CREATE TABLE campaign (
  campaign_id NUMBER(10) PRIMARY KEY,
  campaign_code VARCHAR2(30) NOT NULL UNIQUE,
  campaign_name VARCHAR2(120) NOT NULL,
  campaign_type VARCHAR2(24) NOT NULL,
  channel VARCHAR2(20) NOT NULL,
  starts_at TIMESTAMP NOT NULL,
  ends_at TIMESTAMP NOT NULL,
  budget NUMBER(12,2),
  target_segment VARCHAR2(20),
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_campaign_type CHECK (campaign_type IN ('DISCOUNT','SEASON_SALE','BONUS_POINTS')),
  CONSTRAINT ck_campaign_channel CHECK (channel IN ('APP','EMAIL','WEB','IN_STORE')),
  CONSTRAINT ck_campaign_dates CHECK (ends_at > starts_at),
  CONSTRAINT ck_campaign_budget CHECK (budget >= 0),
  CONSTRAINT ck_campaign_segment CHECK (target_segment IN ('STANDARD','VIP'))
);

CREATE TABLE customer_order (
  order_id NUMBER(14) PRIMARY KEY,
  customer_id NUMBER(12) NOT NULL REFERENCES customer(customer_id),
  store_id NUMBER(10) REFERENCES store(store_id),
  campaign_id NUMBER(10) REFERENCES campaign(campaign_id),
  ordered_at TIMESTAMP NOT NULL,
  order_channel VARCHAR2(16) NOT NULL,
  order_status VARCHAR2(16) NOT NULL,
  currency_code CHAR(3) NOT NULL,
  gross_amount NUMBER(12,2) NOT NULL,
  discount_amount NUMBER(12,2) NOT NULL,
  net_amount NUMBER(12,2) NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT ck_order_channel CHECK (order_channel IN ('STORE','WEB','MOBILE')),
  CONSTRAINT ck_order_status CHECK (order_status IN ('COMPLETED','CANCELLED','RETURNED')),
  CONSTRAINT ck_order_amount CHECK (gross_amount >= 0 AND discount_amount >= 0 AND net_amount = gross_amount - discount_amount),
  CONSTRAINT ck_order_store CHECK ((order_channel = 'STORE' AND store_id IS NOT NULL) OR (order_channel IN ('WEB','MOBILE') AND store_id IS NULL)),
  CONSTRAINT ck_order_dates CHECK (updated_at >= ordered_at)
);

CREATE TABLE order_line (
  order_id NUMBER(14) NOT NULL,
  line_no NUMBER(5) NOT NULL,
  product_id NUMBER(12) NOT NULL REFERENCES product(product_id),
  quantity NUMBER(5) NOT NULL,
  unit_price NUMBER(10,2) NOT NULL,
  discount_amount NUMBER(10,2) NOT NULL,
  line_net_amount NUMBER(12,2) NOT NULL,
  points_earned NUMBER(10) NOT NULL,
  updated_at TIMESTAMP NOT NULL,
  CONSTRAINT pk_order_line PRIMARY KEY (order_id,line_no),
  CONSTRAINT fk_order_line_order FOREIGN KEY (order_id)
    REFERENCES customer_order(order_id) ON DELETE CASCADE,
  CONSTRAINT ck_line_amount CHECK (line_no > 0 AND quantity > 0 AND unit_price > 0 AND discount_amount >= 0 AND line_net_amount = quantity * unit_price - discount_amount AND points_earned >= 0)
);

CREATE TABLE loyalty_event (
  event_id NUMBER(16) PRIMARY KEY,
  customer_id NUMBER(12) NOT NULL REFERENCES customer(customer_id),
  order_id NUMBER(14) REFERENCES customer_order(order_id),
  event_at TIMESTAMP NOT NULL,
  event_type VARCHAR2(20) NOT NULL,
  points_delta NUMBER(10) NOT NULL,
  source VARCHAR2(24) NOT NULL,
  description VARCHAR2(240),
  expires_at TIMESTAMP,
  CONSTRAINT ck_event_type CHECK (event_type IN ('EARN','REDEEM','EXPIRE','ADJUST')),
  CONSTRAINT ck_event_source CHECK (source IN ('ORDER','CAMPAIGN','MANUAL','EXPIRATION')),
  CONSTRAINT ck_event_sign CHECK ((event_type = 'EARN' AND points_delta > 0) OR (event_type IN ('REDEEM','EXPIRE') AND points_delta < 0) OR (event_type = 'ADJUST' AND points_delta <> 0)),
  CONSTRAINT ck_event_expiry CHECK (expires_at IS NULL OR expires_at > event_at)
);


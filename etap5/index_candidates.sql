-- Kandydaci do osobnych eksperymentow. Nie uruchamiac wszystkich naraz.
-- Zakres na surowej dacie i statusie (T1, T5):
CREATE INDEX ix_co_status_date ON customer_order (order_status, ordered_at);
-- Kanal, status i data (T2):
CREATE INDEX ix_co_channel_status_date ON customer_order (order_channel, order_status, ordered_at);
-- Funkcja miesiaca w zlaczeniu T1:
CREATE INDEX ix_co_order_month ON customer_order (TRUNC(ordered_at, 'MM'));
-- Funkcja dnia w agregacji T2:
CREATE INDEX ix_co_order_day ON customer_order (TRUNC(ordered_at));
-- Kampania i czas zamowienia (T3, T4):
CREATE INDEX ix_co_campaign_date ON customer_order (campaign_id, ordered_at);
-- Klient i czas zamowienia (T3, T5, T6):
CREATE INDEX ix_co_customer_date ON customer_order (customer_id, ordered_at);
-- Istniejace zdarzenia bonusowe oraz referencje T6:
CREATE INDEX ix_le_order_type_source ON loyalty_event (order_id, event_type, source);
-- Data startu i konca kampanii, testowane osobno:
CREATE INDEX ix_campaign_starts ON campaign (starts_at);
CREATE INDEX ix_campaign_ends ON campaign (ends_at);

-- Run once in the LOYALTY schema on an existing database.
-- A fresh load from schema.sql already has the cascading FK.
DECLARE
  v_name user_constraints.constraint_name%TYPE;
  v_rule user_constraints.delete_rule%TYPE;
BEGIN
  SELECT child.constraint_name, child.delete_rule
    INTO v_name, v_rule
    FROM user_constraints child
    JOIN user_constraints parent
      ON parent.constraint_name = child.r_constraint_name
   WHERE child.table_name = 'ORDER_LINE'
     AND child.constraint_type = 'R'
     AND parent.table_name = 'CUSTOMER_ORDER';

  IF v_rule <> 'CASCADE' OR v_name <> 'FK_ORDER_LINE_ORDER' THEN
    EXECUTE IMMEDIATE 'ALTER TABLE order_line DROP CONSTRAINT "' || v_name || '"';
    EXECUTE IMMEDIATE 'ALTER TABLE order_line ADD CONSTRAINT fk_order_line_order '
      || 'FOREIGN KEY (order_id) REFERENCES customer_order(order_id) '
      || 'ON DELETE CASCADE';
  END IF;
END;
/

SELECT constraint_name, delete_rule, status, validated
FROM user_constraints
WHERE table_name = 'ORDER_LINE'
  AND constraint_name = 'FK_ORDER_LINE_ORDER';

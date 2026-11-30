-- ==========================================
-- BLINKIT GROCERY SALES ANALYTICS DATABASE QUERIES
-- Database System: MySQL 8.0
-- (CONCAT / IF NOT EXISTS / NULLIF below are MySQL syntax; on SQL Server
--  the same logic needs CREATE DATABASE without IF NOT EXISTS and ISNULL
--  in place of NULLIF.)
-- ==========================================

-- ------------------------------------------
-- 1. DATABASE & TABLES SETUP
-- ------------------------------------------
CREATE DATABASE IF NOT EXISTS blinkit_analytics;
USE blinkit_analytics;

-- Create Products Table
CREATE TABLE IF NOT EXISTS products (
    product_id INT PRIMARY KEY,
    product_name VARCHAR(255),
    category VARCHAR(100),
    brand VARCHAR(100),
    price DECIMAL(10,2),
    mrp DECIMAL(10,2),
    margin_percentage DECIMAL(5,2),
    shelf_life_days INT,
    min_stock_level INT,
    max_stock_level INT
);

-- Create Customers Table
CREATE TABLE IF NOT EXISTS customers (
    customer_id INT PRIMARY KEY,
    customer_name VARCHAR(150),
    email VARCHAR(150),
    phone VARCHAR(20),
    address VARCHAR(255),
    area VARCHAR(100),
    pincode VARCHAR(20),
    registration_date DATE,
    customer_segment VARCHAR(50),
    total_orders INT,
    avg_order_value DECIMAL(10,2)
);

-- Create Orders Table
CREATE TABLE IF NOT EXISTS orders (
    order_id BIGINT PRIMARY KEY,
    customer_id INT,
    order_date DATETIME,
    promised_delivery_time DATETIME,
    actual_delivery_time DATETIME,
    delivery_status VARCHAR(50),
    order_total DECIMAL(10,2),
    payment_method VARCHAR(50),
    delivery_partner_id INT,
    store_id INT,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

-- Create Order Items Table (Junction Table)
CREATE TABLE IF NOT EXISTS order_items (
    order_id BIGINT,
    product_id INT,
    quantity INT,
    unit_price DECIMAL(10,2),
    PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders (order_id),
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id) REFERENCES products (product_id)
);

-- Create Delivery Performance Table
CREATE TABLE IF NOT EXISTS delivery_performance (
    order_id BIGINT PRIMARY KEY,
    delivery_partner_id INT,
    promised_time DATETIME,
    actual_time DATETIME,
    delivery_time_minutes INT,
    distance_km DECIMAL(5,2),
    delivery_status VARCHAR(50),
    reasons_if_delayed VARCHAR(255),
    CONSTRAINT fk_delivery_order
        FOREIGN KEY (order_id) REFERENCES orders (order_id)
);

-- Create Customer Feedback Table
CREATE TABLE IF NOT EXISTS customer_feedback (
    feedback_id INT PRIMARY KEY,
    order_id BIGINT,
    customer_id INT,
    rating INT,
    feedback_text TEXT,
    feedback_category VARCHAR(100),
    sentiment VARCHAR(50),
    feedback_date DATE,
    CONSTRAINT fk_feedback_order
        FOREIGN KEY (order_id) REFERENCES orders (order_id),
    CONSTRAINT fk_feedback_customer
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

-- Create Marketing Performance Table
-- No single-column primary key: one campaign has one row per date, so the
-- natural key is (campaign_id, date). The stored `roas` column is redundant
-- (spend and revenue_generated already determine it) and is kept only for
-- compatibility with the committed Marketing.csv export.
CREATE TABLE IF NOT EXISTS marketing_performance (
    campaign_id INT,
    campaign_name VARCHAR(100),
    date DATE,
    target_audience VARCHAR(100),
    channel VARCHAR(50),
    impressions INT,
    clicks INT,
    conversions INT,
    spend DECIMAL(10,2),
    revenue_generated DECIMAL(10,2),
    roas DECIMAL(5,2),
    PRIMARY KEY (campaign_id, date)
);

-- Create Inventory Table
-- One row per product per date; the natural key is (product_id, date).
CREATE TABLE IF NOT EXISTS inventory (
    product_id INT,
    date DATE,
    stock_received INT,
    damaged_stock INT,
    PRIMARY KEY (product_id, date),
    CONSTRAINT fk_inventory_product
        FOREIGN KEY (product_id) REFERENCES products (product_id)
);

-- ------------------------------------------
-- 1b. INDEXES (join / filter columns used by the queries below)
-- ------------------------------------------
CREATE INDEX idx_orders_customer_id ON orders (customer_id);
CREATE INDEX idx_orders_order_date ON orders (order_date);
CREATE INDEX idx_orders_store_id ON orders (store_id);
CREATE INDEX idx_order_items_product_id ON order_items (product_id);
CREATE INDEX idx_feedback_order_id ON customer_feedback (order_id);
CREATE INDEX idx_feedback_sentiment ON customer_feedback (sentiment);
CREATE INDEX idx_marketing_channel ON marketing_performance (channel);


-- ------------------------------------------
-- 2. DATA CLEANING & STANDARDIZATION
-- ------------------------------------------
-- Fix missing delay reasons in delivery performance
UPDATE delivery_performance
SET reasons_if_delayed = 'On Time'
WHERE reasons_if_delayed IS NULL;


-- ------------------------------------------
-- 3. KEY PERFORMANCE INDICATORS (KPIs)
-- ------------------------------------------
-- I. Total Revenue
SELECT CONCAT('₹', ROUND(SUM(order_total)/10000000, 2), ' Cr') AS Total_Revenue
FROM orders;

-- II. Total Orders
SELECT COUNT(*) AS Total_Orders
FROM orders;

-- III. Total Unique Customers
SELECT COUNT(DISTINCT customer_id) AS Total_Customers
FROM orders;

-- IV. Average Order Value (AOV)
SELECT CONCAT('₹', ROUND(AVG(order_total), 2)) AS Avg_Order_Value
FROM orders;

-- V. Average Delivery Time
SELECT ROUND(AVG(delivery_time_minutes), 1) AS Avg_Delivery_Time_Minutes
FROM delivery_performance;

-- VI. On-Time Delivery %
SELECT
    CONCAT(ROUND(SUM(CASE WHEN delivery_status = 'On Time' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1), '%') AS On_Time_Delivery_Rate
FROM orders;


-- ------------------------------------------
-- 4. BUSINESS PERFORMANCE ANALYSIS
-- ------------------------------------------
-- I. Revenue by Category (Top Categories)
SELECT
    p.category,
    CONCAT('₹', ROUND(SUM(oi.quantity * oi.unit_price)/100000, 2), ' Lakh') AS Category_Revenue,
    SUM(oi.quantity) AS Items_Sold
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
GROUP BY p.category
ORDER BY SUM(oi.quantity * oi.unit_price) DESC;

-- II. Revenue by Store / Zone
SELECT
    store_id,
    CONCAT('₹', ROUND(SUM(order_total)/100000, 2), ' Lakh') AS Store_Revenue,
    COUNT(order_id) AS Total_Orders
FROM orders
GROUP BY store_id
ORDER BY SUM(order_total) DESC;

-- III. Customer Sentiment Analysis
-- CTE replaces the scalar subquery so the feedback total is scanned once.
WITH feedback_totals AS (
    SELECT COUNT(*) AS total_feedback FROM customer_feedback
)
SELECT
    sentiment,
    COUNT(*) AS Feedback_Count,
    ROUND(COUNT(*) * 100.0 / (SELECT total_feedback FROM feedback_totals), 1) AS Percentage
FROM customer_feedback
GROUP BY sentiment
ORDER BY Feedback_Count DESC;

-- IV. Campaign Marketing Performance (Top Channels by ROAS)
-- NULLIF guards the division: a channel with zero recorded spend returns
-- NULL ROAS instead of erroring out.
SELECT
    channel,
    SUM(spend) AS Total_Spend,
    SUM(revenue_generated) AS Total_Revenue,
    ROUND(SUM(revenue_generated) / NULLIF(SUM(spend), 0), 2) AS Average_ROAS
FROM marketing_performance
GROUP BY channel
ORDER BY Average_ROAS DESC;

-- V. Inventory Loss Analysis (Top Categories by Damaged Stock)
-- NULLIF guards the division: a category with zero stock received returns
-- NULL damage rate instead of erroring out.
SELECT
    p.category,
    SUM(inv.stock_received) AS Total_Stock_Received,
    SUM(inv.damaged_stock) AS Total_Damaged_Stock,
    ROUND(SUM(inv.damaged_stock) * 100.0 / NULLIF(SUM(inv.stock_received), 0), 2) AS Damage_Rate_Percentage
FROM inventory inv
JOIN products p ON inv.product_id = p.product_id
GROUP BY p.category
ORDER BY Total_Damaged_Stock DESC;

use ecommerce_friction;

-- 1.) The distinct order_status values in olist_orders.
select distinct order_status 
from olist_orders;
-- 2) The total count of orders for each status.
select order_status,
count(*) from olist_orders
group by order_status;
-- 3) The percentage of total orders that each status represents.
select order_status,  
round(count(*) * 100 /(select count(*) from olist_orders),2)
as Percentage 
from olist_orders
group by order_status;
-- 4.) Order the results from highest to lowest volume.
select order_status,  
round(count(*) * 100 /(select count(*) from olist_orders),2)
as Percentage 
from olist_orders
group by order_status
order by round(count(*) * 100 /(select count(*) from olist_orders),2) desc;

-- 5.) Timestamp Integrity & Date Range Audit
select order_id from olist_orders
where order_status = "delivered"
and order_delivered_customer_date is null;

SELECT 
    MIN(order_purchase_timestamp) AS earliest_order,
    MAX(order_purchase_timestamp) AS latest_order
FROM olist_orders;

-- 6 ) How often do customers actually return and make a repeat purchase?
WITH customer_order_counts AS (
SELECT c.customer_unique_id,
count(distinct o.order_id) as total_orders
from olist_customers c join olist_orders o
on c.customer_id = o.customer_id
where o.order_status = "delivered"
and o.order_delivered_customer_date is not null
group by c.customer_unique_id
)

select count(*) as total_unique_customers,
sum(case when total_orders = 1 then 1 end ) as single_order_customers,
sum(case when total_orders > 1 then 1 end ) as repeated_order_customers,
round(sum(case when total_orders > 1 then 1 end ) *100 / count(*), 2) as repeat_purchase_rate
from customer_order_counts;

-- 7.)
--  Query  for all valid delivered orders 
-- Total Delivered OrdersTotal, 
--  On-Time / Early Orders
 -- On-Time Delivery Rate (%)
 -- Average Actual Delivery Time (in days)
 -- Average Estimated Delivery Time (in days)
 -- Average Delivery Delay (in days) — calculated only across the subset of orders that were actually late.


select count(*) as total_delivered_orders ,
sum(case when order_delivered_customer_date <= order_estimated_delivery_date then 1 end) as 
total_on_time_or_early_orders,
sum(case when order_delivered_customer_date > order_estimated_delivery_date then 1 end) as 
total_delayed_orders,
round(sum(case when order_delivered_customer_date <= order_estimated_delivery_date then 1 end) 
  * 100 / count(*) ,2) as on_time_delivery_rate,
round(avg(datediff(order_delivered_customer_date, order_purchase_timestamp)),2) as 
Average_Actual_Delivery_Time_in_days ,
round(avg(datediff(order_estimated_delivery_date, order_purchase_timestamp)),2) as 
Average_Estimated_Delivery_Time_in_days ,
round(AVG(CASE WHEN order_delivered_customer_date > order_estimated_delivery_date 
THEN DATEDIFF(order_delivered_customer_date, order_estimated_delivery_date) END),2)
as Average_Delivery_Delay_for_late_orders_only 
from olist_orders
where order_status = 'delivered' 
AND order_delivered_customer_date IS NOT NULL ;

-- 8.) Next Analytical Milestone: Bridging Fulfillment Friction to Customer Satisfaction

SELECT 
    CASE 
        WHEN o.order_delivered_customer_date <= o.order_estimated_delivery_date THEN 'On-Time / Early'
        ELSE 'Delayed'
    END AS delivery_performance,
    COUNT(r.review_id) AS review_count,
    ROUND(AVG(r.review_score), 2) AS average_review_score,
    ROUND(100.0 * SUM(CASE WHEN r.review_score = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS one_star_pct,
    ROUND(100.0 * SUM(CASE WHEN r.review_score = 5 THEN 1 ELSE 0 END) / COUNT(*), 2) AS five_star_pct
FROM olist_orders o
JOIN olist_order_reviews r ON o.order_id = r.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY delivery_performance;

-- 9.) Next Analytical Milestone: Does First-Order Delay Kill Repeat Purchasing?

with cte as (
select c.customer_id,
CASE 
        WHEN o.order_delivered_customer_date <= o.order_estimated_delivery_date THEN 'On-Time / Early'
        ELSE 'Delayed'
END AS delivery_performance,
row_number() over(partition by c.customer_unique_id order by o.order_purchase_timestamp asc) as rn,
COUNT(o.order_id) OVER (PARTITION BY c.customer_unique_id) as order_count 
from olist_orders o 
join olist_customers c
on o.customer_id = c.customer_id
where  o.order_status = 'delivered' 
  AND o.order_delivered_customer_date IS NOT NULL)

select  delivery_performance,
round(sum(case when order_count > 1 then 1 end) * 100 / count(*),2) 
as repeat_purchase_rate  
from cte 
where rn = 1 
group by delivery_performance;

-- 10.) Next Analytical Milestone: The Fulfillment Delay "Friction Curve"

select 
case 
WHEN DATEDIFF(o.order_estimated_delivery_date, o.order_delivered_customer_date) > 7 THEN '1. > 7 Days Early'
WHEN DATEDIFF(o.order_estimated_delivery_date, o.order_delivered_customer_date) BETWEEN 1 AND 7 THEN '2. 1 to 7 Days Early'
WHEN DATEDIFF(o.order_estimated_delivery_date, o.order_delivered_customer_date) = 0 THEN '3. On-Time / Same Day'
WHEN DATEDIFF(o.order_estimated_delivery_date, o.order_delivered_customer_date) BETWEEN -3 AND -1 THEN '4. 1 to 3 Days Late'
WHEN DATEDIFF(o.order_estimated_delivery_date, o.order_delivered_customer_date) BETWEEN -7 AND -4 THEN '5. 4 to 7 Days Late'
ELSE '6. > 7 Days Late' end as Delivery_Bucket,
count(o.order_id) as 'Order Count',
round(count(o.order_id) * 100 / sum(count(*)) over(),2) as 'Share of Total Orders (%)',
round(avg(r.review_score),2) as 'Average Review Score',
round(sum(case when r.review_score = 1 then 1 end) * 100  / count(*) ,2) as '1-Star Review Rate (%)',
round(sum(case when r.review_score = 5 then 1 end) * 100  / count(*),2) as '5-Star Review Rate (%)'
from olist_orders o 
join olist_order_reviews r 
on o.order_id = r.order_id 
where o.order_status = 'delivered' 
AND o.order_delivered_customer_date IS NOT NULL
group by Delivery_Bucket
order by Delivery_Bucket asc ;












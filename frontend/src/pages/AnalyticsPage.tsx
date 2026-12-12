import { useState } from "react";
import {
  Box,
  Button,
  Card,
  CardContent,
  CardHeader,
  Grid,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import MonetizationOnOutlinedIcon from "@mui/icons-material/MonetizationOnOutlined";
import RefreshIcon from "@mui/icons-material/Refresh";
import ShoppingBagOutlinedIcon from "@mui/icons-material/ShoppingBagOutlined";
import ShoppingCartOutlinedIcon from "@mui/icons-material/ShoppingCartOutlined";
import TrendingUpIcon from "@mui/icons-material/TrendingUp";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EmptyState } from "../components/EmptyState";
import { ErrorAlert } from "../components/ErrorAlert";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { PageHeader } from "../components/PageHeader";
import { StatCard } from "../components/StatCard";
import { useAsyncData } from "../hooks/useAsyncData";
import { retailflowApi } from "../services/retailflowApi";
import { formatCurrency, formatNumber } from "../utils/formatters";

export function AnalyticsPage() {
  const [granularity, setGranularity] = useState<"daily" | "monthly">("monthly");

  const overviewQuery = useAsyncData(() => retailflowApi.getAnalyticsOverview(), []);
  const revenueQuery = useAsyncData(
    () => retailflowApi.getRevenueAnalytics({ granularity }),
    [granularity]
  );
  const productsQuery = useAsyncData(
    () => retailflowApi.getProductAnalytics({ page: 1, page_size: 8, sort_by: "net_revenue" }),
    []
  );
  const customersQuery = useAsyncData(
    () => retailflowApi.getCustomerAnalytics({ page: 1, page_size: 8, sort_by: "lifetime_revenue" }),
    []
  );

  const overview = overviewQuery.data;
  const revenue = revenueQuery.data;
  const products = productsQuery.data?.items ?? [];
  const customers = customersQuery.data?.items ?? [];
  const error =
    overviewQuery.error || revenueQuery.error || productsQuery.error || customersQuery.error;

  const reloadAll = () => {
    void overviewQuery.reload();
    void revenueQuery.reload();
    void productsQuery.reload();
    void customersQuery.reload();
  };

  const trendSeries = (revenue?.trend ?? []).map((t) => ({
    ...t,
    net_revenue_num: Number(t.net_revenue),
    profit_num: Number(t.profit_amount),
  }));

  const categorySeries = (revenue?.by_category ?? []).map((c) => ({
    ...c,
    net_revenue_num: Number(c.net_revenue),
  }));

  return (
    <Box>
      <PageHeader
        title="Warehouse Analytics"
        subtitle="Star-schema BI metrics powered by analytics.fact_sales, dim_product, dim_customer, and dim_date."
        actions={
          <>
            <ToggleButtonGroup
              size="small"
              exclusive
              value={granularity}
              onChange={(_, val) => val && setGranularity(val)}
            >
              <ToggleButton value="daily">Daily</ToggleButton>
              <ToggleButton value="monthly">Monthly</ToggleButton>
            </ToggleButtonGroup>
            <Button variant="outlined" startIcon={<RefreshIcon />} onClick={reloadAll}>
              Refresh
            </Button>
          </>
        }
      />

      {error && <ErrorAlert message={error} onRetry={reloadAll} />}
      {overviewQuery.loading && !overview && <LoadingSkeleton cards={4} />}

      {overview && (
        <Grid container spacing={2.5} sx={{ mb: 3 }}>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Total Net Revenue"
              value={formatCurrency(overview.total_revenue)}
              icon={<MonetizationOnOutlinedIcon />}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Total Orders"
              value={formatNumber(overview.total_orders)}
              subtitle={`${formatNumber(overview.total_line_items)} line items`}
              icon={<ShoppingCartOutlinedIcon />}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Average Order Value"
              value={formatCurrency(overview.average_order_value)}
              icon={<ShoppingBagOutlinedIcon />}
            />
          </Grid>
          <Grid item xs={12} sm={6} md={3}>
            <StatCard
              label="Gross Profit"
              value={formatCurrency(overview.total_profit)}
              icon={<TrendingUpIcon />}
              accentColor="secondary.main"
            />
          </Grid>
        </Grid>
      )}

      <Grid container spacing={2.5} sx={{ mb: 3 }}>
        <Grid item xs={12} lg={7}>
          <Card sx={{ height: "100%" }}>
            <CardHeader
              title={granularity === "daily" ? "Sales by Date" : "Monthly Revenue Trends"}
            />
            <CardContent sx={{ height: 320 }}>
              {trendSeries.length === 0 ? (
                <EmptyState
                  title="No sales data loaded"
                  description="Execute customer, product, and order ETL pipelines to unlock revenue trend charts."
                />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={trendSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="period" />
                    <YAxis />
                    <Tooltip formatter={(val: number) => formatCurrency(val)} />
                    <Area
                      type="monotone"
                      dataKey="net_revenue_num"
                      name="Net Revenue"
                      stroke="#0F4C81"
                      fill="#BFDBFE"
                    />
                    <Area
                      type="monotone"
                      dataKey="profit_num"
                      name="Profit"
                      stroke="#0D9488"
                      fill="#99F6E4"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} lg={5}>
          <Card sx={{ height: "100%" }}>
            <CardHeader title="Sales by Category" />
            <CardContent sx={{ height: 320 }}>
              {categorySeries.length === 0 ? (
                <EmptyState
                  title="No category sales yet"
                  description="Category revenue breakdown appears once warehouse sales facts are loaded."
                />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={categorySeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="category" />
                    <YAxis />
                    <Tooltip formatter={(val: number) => formatCurrency(val)} />
                    <Bar dataKey="net_revenue_num" name="Revenue" fill="#0F4C81" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      <Grid container spacing={2.5}>
        <Grid item xs={12} lg={6}>
          <Card>
            <CardHeader title="Top Products" />
            <CardContent sx={{ pt: 0 }}>
              {products.length === 0 ? (
                <EmptyState title="No products loaded" description="Run product_data_etl to load dim_product." />
              ) : (
                <TableContainer>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell>Product</TableCell>
                        <TableCell>Category</TableCell>
                        <TableCell align="right">Units</TableCell>
                        <TableCell align="right">Revenue</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {products.map((p) => (
                        <TableRow key={p.product_key} hover>
                          <TableCell>
                            <Typography variant="body2" fontWeight={600}>
                              {p.product_name}
                            </Typography>
                            <Typography variant="caption" color="text.secondary">
                              {p.product_id}
                            </Typography>
                          </TableCell>
                          <TableCell>{p.category}</TableCell>
                          <TableCell align="right">{formatNumber(p.units_sold)}</TableCell>
                          <TableCell align="right">{formatCurrency(p.net_revenue)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        <Grid item xs={12} lg={6}>
          <Card>
            <CardHeader title="Top Customers" />
            <CardContent sx={{ pt: 0 }}>
              {customers.length === 0 ? (
                <EmptyState title="No customers loaded" description="Run customer_data_etl to load dim_customer." />
              ) : (
                <TableContainer>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell>Customer</TableCell>
                        <TableCell>Segment</TableCell>
                        <TableCell align="right">Orders</TableCell>
                        <TableCell align="right">Lifetime Revenue</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {customers.map((c) => (
                        <TableRow key={c.customer_key} hover>
                          <TableCell>
                            <Typography variant="body2" fontWeight={600}>
                              {c.full_name}
                            </Typography>
                            <Typography variant="caption" color="text.secondary">
                              {c.email}
                            </Typography>
                          </TableCell>
                          <TableCell>{c.segment || "—"}</TableCell>
                          <TableCell align="right">{formatNumber(c.order_count)}</TableCell>
                          <TableCell align="right">{formatCurrency(c.lifetime_revenue)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}

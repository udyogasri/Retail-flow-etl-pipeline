import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { CssBaseline, ThemeProvider } from "@mui/material";
import { SnackbarProvider } from "./hooks/useSnackbar";
import { AppShell } from "./layouts/AppShell";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DataQualityPage } from "./pages/DataQualityPage";
import { DataSourcesPage } from "./pages/DataSourcesPage";
import { ExecutionsPage } from "./pages/ExecutionsPage";
import { LogsPage } from "./pages/LogsPage";
import { PipelinesPage } from "./pages/PipelinesPage";
import { retailflowTheme } from "./theme/theme";

export function AppRoutes() {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/pipelines" element={<PipelinesPage />} />
        <Route path="/runs" element={<ExecutionsPage />} />
        <Route path="/data-sources" element={<DataSourcesPage />} />
        <Route path="/data-quality" element={<DataQualityPage />} />
        <Route path="/analytics" element={<AnalyticsPage />} />
        <Route path="/logs" element={<LogsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export default function App() {
  return (
    <ThemeProvider theme={retailflowTheme}>
      <CssBaseline />
      <SnackbarProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </SnackbarProvider>
    </ThemeProvider>
  );
}

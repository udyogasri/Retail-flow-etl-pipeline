import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "/api";

export const apiClient = axios.create({
  baseURL,
  timeout: 20000,
  headers: {
    "Content-Type": "application/json",
  },
});

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const apiErr = err.response?.data as
      | { error?: { message?: string }; detail?: string; message?: string }
      | undefined;
    return (
      apiErr?.error?.message ||
      apiErr?.detail ||
      apiErr?.message ||
      err.message ||
      "Request failed"
    );
  }
  if (err instanceof Error) {
    return err.message;
  }
  return "An unexpected error occurred";
}

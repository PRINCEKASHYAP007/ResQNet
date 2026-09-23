/**
 * API client for communicating with the backend.
 * Will be expanded in later phases.
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const apiConfig = {
  baseUrl: API_BASE_URL,
};

export async function getHealth(): Promise<{ status: string; database: string }> {
  const response = await fetch(`${API_BASE_URL}/health`);
  if (!response.ok) {
    throw new Error(`Health check failed: ${response.status}`);
  }
  return response.json();
}

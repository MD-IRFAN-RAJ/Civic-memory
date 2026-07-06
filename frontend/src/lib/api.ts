const getApiBaseUrl = () => {
  if (typeof window !== "undefined") {
    const envUrl = process.env.NEXT_PUBLIC_API_BASE_URL;
    // If the env URL is empty, or contains localhost / 127.0.0.1 loopbacks, resolve dynamically
    if (!envUrl || envUrl.includes("localhost") || envUrl.includes("127.0.0.1")) {
      return `http://${window.location.hostname}:8000`;
    }
    return envUrl;
  }
  return process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
};

const API_BASE_URL = getApiBaseUrl();

export type QueryResponse = {
  answer: string;
  sources: Array<{ id: number; title: string; summary?: string | null }>;
  confidence: number;
};

export async function getBackendStatus(): Promise<{ status: string }> {
  const response = await fetch(`${API_BASE_URL}/`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error("Backend status request failed");
  }
  return response.json();
}

export async function uploadRecord(file: File): Promise<{ id: string; status: string }> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/records/upload`, {
    method: "POST",
    headers: {
      "Authorization": "Bearer mock-google-token",
    },
    body: formData,
  });

  if (!response.ok) {
    throw new Error("Upload failed");
  }

  return response.json();
}

export async function processPdf(file: File): Promise<{ id: string; status: string; text: string }> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/process`, {
    method: "POST",
    headers: {
      "Authorization": "Bearer mock-google-token",
    },
    body: formData,
  });

  if (!response.ok) {
    throw new Error("Processing failed");
  }

  return response.json();
}

export async function queryMemory(question: string): Promise<QueryResponse> {
  const response = await fetch(`${API_BASE_URL}/query`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": "Bearer mock-google-token",
    },
    body: JSON.stringify({ question }),
  });

  if (!response.ok) {
    throw new Error("Query failed");
  }

  const data = await response.json();
  
  // Map backend Citation fields to the frontend's expected properties
  return {
    answer: data.answer,
    confidence: data.confidence,
    sources: (data.sources || []).map((src: any) => ({
      id: src.embedding_id,
      title: src.source_title,
      summary: src.snippet,
    })),
  };
}

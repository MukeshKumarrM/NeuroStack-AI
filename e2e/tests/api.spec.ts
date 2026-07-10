/**
 * API smoke tests — verify all major endpoints respond correctly.
 * These run against a live backend and don't require a browser.
 */
import { test, expect } from "@playwright/test";

const API = process.env.API_URL || "http://localhost:8000";

let token: string;
let projectId: string;

test.beforeAll(async ({ request }) => {
  const ts = Date.now();
  const res = await request.post(`${API}/api/auth/register`, {
    data: {
      email: `api_${ts}@neurostack.test`,
      username: `apiuser_${ts}`,
      full_name: "API Test User",
      password: "ApiTest123!",
    },
  });
  expect(res.ok()).toBeTruthy();
  const data = await res.json();
  token = data.access_token;

  // Create project for downstream tests
  const pRes = await request.post(`${API}/api/projects/`, {
    data: { name: "API Smoke Project", type: "classification" },
    headers: { Authorization: `Bearer ${token}` },
  });
  projectId = (await pRes.json()).id;
});

const authHeader = () => ({ Authorization: `Bearer ${token}` });

test.describe("API Health", () => {
  test("GET /health returns healthy", async ({ request }) => {
    const res = await request.get(`${API}/health`);
    expect(res.status()).toBe(200);
    expect((await res.json()).status).toBe("healthy");
  });

  test("GET /metrics returns prometheus data", async ({ request }) => {
    const res = await request.get(`${API}/metrics`);
    expect(res.status()).toBe(200);
  });
});

test.describe("API Auth", () => {
  test("GET /api/auth/me returns user", async ({ request }) => {
    const res = await request.get(`${API}/api/auth/me`, { headers: authHeader() });
    expect(res.status()).toBe(200);
    const user = await res.json();
    expect(user.email).toContain("@neurostack.test");
  });

  test("unauthenticated request returns 401", async ({ request }) => {
    const res = await request.get(`${API}/api/auth/me`);
    expect(res.status()).toBe(401);
  });
});

test.describe("API Projects", () => {
  test("CRUD project lifecycle", async ({ request }) => {
    const create = await request.post(`${API}/api/projects/`, {
      data: { name: "CRUD Test Project", type: "regression" },
      headers: authHeader(),
    });
    expect(create.status()).toBe(201);
    const proj = await create.json();
    expect(proj.name).toBe("CRUD Test Project");

    const get = await request.get(`${API}/api/projects/${proj.id}`, { headers: authHeader() });
    expect(get.status()).toBe(200);

    const del = await request.delete(`${API}/api/projects/${proj.id}`, { headers: authHeader() });
    expect(del.status()).toBe(204);
  });
});

test.describe("API Datasets", () => {
  test("upload CSV dataset", async ({ request }) => {
    const csv = "col1,col2,label\n1,2,0\n3,4,1\n5,6,0\n7,8,1\n";
    const res = await request.post(`${API}/api/datasets/upload`, {
      headers: authHeader(),
      multipart: {
        project_id: projectId,
        name: "api_test_dataset",
        file: { name: "test.csv", mimeType: "text/csv", buffer: Buffer.from(csv) },
      },
    });
    expect(res.status()).toBe(201);
    const data = await res.json();
    expect(data.row_count).toBe(4);
    expect(data.column_count).toBe(3);
    expect(data.quality_score).toBeGreaterThan(0);
  });
});

test.describe("API Analytics", () => {
  test("GET /api/analytics/overview returns stats", async ({ request }) => {
    const res = await request.get(`${API}/api/analytics/overview`, { headers: authHeader() });
    expect(res.status()).toBe(200);
    const data = await res.json();
    expect(typeof data.projects).toBe("number");
    expect(typeof data.models).toBe("number");
  });

  test("GET /api/analytics/algorithms/usage returns list", async ({ request }) => {
    const res = await request.get(`${API}/api/analytics/algorithms/usage`, { headers: authHeader() });
    expect(res.status()).toBe(200);
    const data = await res.json();
    expect(Array.isArray(data.algorithms)).toBe(true);
  });
});

test.describe("API Billing", () => {
  test("GET /api/billing/plans returns all plans", async ({ request }) => {
    const res = await request.get(`${API}/api/billing/plans`);
    expect(res.status()).toBe(200);
    const { plans } = await res.json();
    expect(plans.free).toBeDefined();
    expect(plans.pro).toBeDefined();
    expect(plans.enterprise).toBeDefined();
  });

  test("GET /api/billing/usage returns utilization", async ({ request }) => {
    const res = await request.get(`${API}/api/billing/usage`, { headers: authHeader() });
    expect(res.status()).toBe(200);
    const data = await res.json();
    expect(data.utilization).toBeDefined();
  });
});

test.describe("API Monitoring", () => {
  test("GET /api/monitoring/overview returns summary", async ({ request }) => {
    const res = await request.get(`${API}/api/monitoring/overview`, { headers: authHeader() });
    expect(res.status()).toBe(200);
    const data = await res.json();
    expect(typeof data.total_deployments).toBe("number");
  });
});

test.describe("API RAG", () => {
  test("upload and chat with text document", async ({ request }) => {
    const content = "NeuroStack AI supports machine learning workflows including training, deployment, and monitoring of models.";
    const upload = await request.post(`${API}/api/rag/documents/upload`, {
      headers: authHeader(),
      multipart: {
        file: { name: "e2e_doc.txt", mimeType: "text/plain", buffer: Buffer.from(content) },
      },
    });
    expect(upload.status()).toBe(201);
    const doc = await upload.json();
    expect(doc.chunk_count).toBeGreaterThan(0);

    const chat = await request.post(`${API}/api/rag/chat`, {
      headers: authHeader(),
      data: {
        session_id: `e2e_${Date.now()}`,
        document_id: doc.id,
        question: "What does NeuroStack support?",
      },
    });
    expect(chat.status()).toBe(200);
    const chatData = await chat.json();
    expect(typeof chatData.answer).toBe("string");
    expect(chatData.answer.length).toBeGreaterThan(5);
  });
});

test.describe("API Keys", () => {
  test("create, list, revoke API key", async ({ request }) => {
    const create = await request.post(`${API}/api/keys/`, {
      data: { name: "E2E Test Key" },
      headers: authHeader(),
    });
    expect(create.status()).toBe(201);
    const key = await create.json();
    expect(key.is_active).toBe(true);
    expect(key.raw_key).toBeTruthy();

    const list = await request.get(`${API}/api/keys/`, { headers: authHeader() });
    const keys = await list.json();
    expect(keys.some((k: any) => k.id === key.id)).toBe(true);
    expect(keys.some((k: any) => k.raw_key !== undefined)).toBe(false);

    const revoke = await request.delete(`${API}/api/keys/${key.id}`, { headers: authHeader() });
    expect([200, 204]).toContain(revoke.status());
  });
});

test.describe("API Fine-Tuning", () => {
  test("supported models endpoint", async ({ request }) => {
    const res = await request.get(`${API}/api/finetuning/models/supported`, {
      headers: authHeader(),
    });
    expect(res.status()).toBe(200);
    const data = await res.json();
    expect(Array.isArray(data.openai)).toBe(true);
    expect(Array.isArray(data.local)).toBe(true);
  });

  test("create fine-tune job with inline data", async ({ request }) => {
    const res = await request.post(`${API}/api/finetuning/`, {
      headers: authHeader(),
      data: {
        name: "E2E Fine-Tune",
        provider: "openai",
        base_model: "gpt-3.5-turbo",
        training_data: [
          { prompt: "What is NLP?", completion: "Natural Language Processing." },
          { prompt: "What is CV?", completion: "Computer Vision." },
        ],
      },
    });
    expect(res.status()).toBe(201);
    const job = await res.json();
    expect(job.status).toBeDefined();
    expect(job.n_training_pairs).toBe(2);

    // Cancel it
    const cancel = await request.delete(`${API}/api/finetuning/${job.id}`, {
      headers: authHeader(),
    });
    expect(cancel.status()).toBe(204);
  });
});

test.describe("API Pipelines", () => {
  test("create, get, delete pipeline", async ({ request }) => {
    const create = await request.post(`${API}/api/pipelines/`, {
      headers: authHeader(),
      data: {
        name: "E2E Pipeline",
        project_id: projectId,
        stages: [
          { id: "s1", name: "Ingest", type: "dataset", config: {}, depends_on: [] },
          { id: "s2", name: "Train", type: "training", config: { algorithm: "random_forest" }, depends_on: ["s1"] },
        ],
      },
    });
    expect(create.status()).toBe(201);
    const pipeline = await create.json();
    expect(pipeline.stages).toHaveLength(2);

    const get = await request.get(`${API}/api/pipelines/${pipeline.id}`, { headers: authHeader() });
    expect(get.status()).toBe(200);

    const del = await request.delete(`${API}/api/pipelines/${pipeline.id}`, { headers: authHeader() });
    expect(del.status()).toBe(204);
  });
});

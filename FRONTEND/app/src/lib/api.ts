export async function rankCandidates(
  jobDescription: string,
  files: File[]
) {

  const formData = new FormData();

  formData.append("job_description", jobDescription);

  files.forEach((file) => {
    formData.append("resumes", file);
  });

  const response = await fetch(
    "http://127.0.0.1:5000/rank",
    {
      method: "POST",
      body: formData,
    }
  );

  if (!response.ok) {
    // The API returns {"error": "..."} with a user-safe message (validation, size limits).
    let message = "Failed to rank candidates";
    try {
      const body = await response.json();
      if (body && typeof body.error === "string") message = body.error;
    } catch {
      // Non-JSON error body: keep the generic message.
    }
    throw new Error(message);
  }

  return response.json();
}
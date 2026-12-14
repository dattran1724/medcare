def login_patient(client, email="patient@backend-tests.invalid"):
    credentials = {"email": email, "password": "SyntheticPatient123!"}
    response = client.post("/auth/register", json={"name": "Test Patient", **credentials})
    if response.status_code == 409:
        response = client.post("/auth/login", json=credentials)
    assert response.status_code in {200, 201}, response.text
    return response.json()["user"]["id"]

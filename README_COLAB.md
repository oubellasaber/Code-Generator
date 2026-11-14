# 🚀 Running the Project on Google Colab with ngrok

Since Google Colab requires your active Google account session, third-party agents cannot remotely log into Colab for you. However, a pre-configured, turnkey notebook has been generated for you:

📁 **Notebook File**: [run_on_colab.ipynb](file:///C:/Users/Lenovo/Desktop/projet_py/run_on_colab.ipynb)

---

## 📋 Quick Steps (1-Minute Setup)

1. Open **[Google Colab](https://colab.research.google.com/)**.
2. Click **File** > **Upload notebook** (or drag & drop `run_on_colab.ipynb`).
3. Set the hardware accelerator:
   - Go to **Runtime** > **Change runtime type**.
   - Select **T4 GPU** (recommended for Salesforce CodeGen AI model) and click **Save**.
4. Click **Runtime** > **Run all** (or press `Ctrl + F9`).

---

## ⚙️ What the Notebook Does Automatically

1. **Configures MariaDB (MySQL)**: Starts the database daemon and creates the required `codehistory` database.
2. **Downloads your project**: Pulls `projetpythongirls` from your Google Drive link using `gdown`.
3. **Installs dependencies**: Installs FastAPI, SQLAlchemy, PyTorch, Transformers, and `pyngrok`.
4. **Connects ngrok**:
   - Applies your auth token: `2hWfx8SA3dgprRpeMIjXs9F4EWn_6GecFAtyRUMDuujywQTJb`
   - Opens a tunnel for the FastAPI Backend on port `8000` (outputs a public `https://....ngrok-free.app` URL and Swagger docs `/docs`).
5. **Configures & runs React Frontend**:
   - Automatically patches the React frontend's `API_URL` to point to the new ngrok public backend URL (preventing `localhost:8000` network errors).
   - Opens a tunnel for the React App on port `3000`.
   - Starts the web application.

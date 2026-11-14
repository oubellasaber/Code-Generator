# backend/ai/model.py
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import torch
import os

MODEL_NAME = "deepseek-ai/deepseek-coder-1.3b-base"

# Folder for disk offloading
OFFLOAD_DIR = "./model_offload"
os.makedirs(OFFLOAD_DIR, exist_ok=True)

# FORCE CPU (Windows safe)
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    device_map="auto",          # allow disk offload
    offload_folder=OFFLOAD_DIR, # REQUIRED
    torch_dtype=torch.float32,  # CPU safe
    low_cpu_mem_usage=True
)

code_generator = pipeline(
    "text-generation",
    model=model,
    tokenizer=tokenizer
)

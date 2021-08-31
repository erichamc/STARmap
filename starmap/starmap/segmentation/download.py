import os
import urllib.request

dir_path = os.path.dirname(os.path.realpath(__file__))

model_location = "https://www.cellpose.org/models"
model_path = os.path.join(dir_path, "cellpose_models")
os.makedirs(model_path, exist_ok=True)

models = [
    "cyto_0",
    "cyto_1",
    "cyto_2",
    "cyto_3",
    "size_cyto_0.npy",
    "cytotorch_0",
    "cytotorch_1",
    "cytotorch_2",
    "cytotorch_3",
    "size_cytotorch_0.npy",
    "cyto2torch_0",
    "cyto2torch_1",
    "cyto2torch_2",
    "cyto2torch_3",
    "size_cyto2torch_0.npy",
    "nuclei_0",
    "nuclei_1",
    "nuclei_2",
    "nuclei_3",
    "size_nuclei_0.npy",
    "nucleitorch_0",
    "nucleitorch_1",
    "nucleitorch_2",
    "nucleitorch_3",
    "size_nucleitorch_0.npy",
]
for model in models:
    if model.find("torch") >= 0:
        url = f"{model_location}/{model}"
        path = os.path.join(model_path, model)
        print("Downloading %s to %s" % (url, path))
        urllib.request.urlretrieve(url, path)

import stringcase

from starmap.pipeline import specifications


def insert_spec(models):
    for stage, params_list in specifications.PARAMS.items():
        model_name = stringcase.pascalcase(f"{stage}_params")
        model = getattr(models, model_name)
        for params in params_list:
            model.insert1(params)
    for spec in specifications.SPECIFICATIONS:
        models.Specification.insert1(spec)


if __name__ == "__main__":
    from starmap import pipeline

    models = pipeline.get_models()
    insert_spec(models)

import stringcase

from starmap.pipeline import specifications


def insert_spec(models, skip_duplicates=False):
    for stage, params_list in specifications.PARAMS.items():
        model_name = stringcase.pascalcase(f"{stage}_params")
        model = getattr(models, model_name)
        for params in params_list:
            model.insert1(params, skip_duplicates=skip_duplicates)
    for spec in specifications.SPECIFICATIONS:
        models.Specification.insert1(spec, skip_duplicates=skip_duplicates)


if __name__ == "__main__":
    from starmap import pipeline

    models = pipeline.get_models()
    insert_spec(models, skip_duplicates=True)

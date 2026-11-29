from forge.models.window_controller.build import build as build_model


def build(config):
    model = build_model(config)
    return tuple(instance.location * part.shape for part in model.parts for instance in part.instances)

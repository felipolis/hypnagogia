import torch

from hypnagogia_engine.dreaming.cutouts import Cutouts
from hypnagogia_engine.dreaming.gradients import clamp_with_grad, snap_to_codebook

CUT_SIZE = 16
COUNT = 6


def test_cuts_a_batch_of_square_crops_for_clip() -> None:
    cutouts = Cutouts(CUT_SIZE, COUNT, power=1.0)
    batch = cutouts(torch.rand(1, 3, 48, 64))
    assert batch.shape == (COUNT, 3, CUT_SIZE, CUT_SIZE)


def test_snapping_returns_codes_but_lets_gradients_reach_the_latents() -> None:
    codes = torch.tensor([[0.0, 0.0], [1.0, 1.0]])
    latents = torch.tensor([[[[0.2, 0.1], [0.9, 0.8]]]], requires_grad=True)
    snapped = snap_to_codebook(latents, codes)
    assert torch.equal(snapped.detach(), torch.tensor([[[[0.0, 0.0], [1.0, 1.0]]]]))
    snapped.sum().backward()
    assert latents.grad is not None
    assert torch.equal(latents.grad, torch.ones_like(latents))


def test_clamping_still_pulls_values_back_into_range() -> None:
    values = torch.tensor([1.5, 0.5], requires_grad=True)
    clamped = clamp_with_grad(values, 0.0, 1.0)
    assert torch.equal(clamped.detach(), torch.tensor([1.0, 0.5]))
    # Minimizing pushes the overshooting value down, back inside: that gradient survives.
    clamped.sum().backward()
    assert values.grad is not None
    assert torch.equal(values.grad, torch.tensor([1.0, 1.0]))

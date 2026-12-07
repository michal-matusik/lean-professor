# Concept map: PyTorch Foundations

A living map. Add, split, merge or reorder concepts any time, then log it:
`python study.py change --what map --reason "split autograd into graph + accumulation after 2 failures"`

Format, one concept per line (`needs`, `src`, `goal` and `read` are optional):
`- \`id\` Title | needs: id1, id2 | src: source-id, source-id | goal: what you can do when you know it | read: one short resource worth reading`

Keep concepts small enough that one 10–30 minute item can test one of them.

## M1 Tensors
- `tensor.create` Creating tensors: dtype, device, shape | src: d2l-ndarray, pt-basics-tensors | goal: build tensors of a given shape/dtype/device and predict memory sharing with NumPy
- `tensor.index` Indexing, slicing, views vs copies | needs: tensor.create | src: d2l-ndarray, pt-basics-tensors | goal: predict whether an op returns a view and what in-place writes affect
- `tensor.broadcast` Broadcasting rules | needs: tensor.index | src: d2l-ndarray | goal: predict result shapes or errors for any pair of shapes
- `tensor.reduce` Reductions and axes (sum/mean/keepdim) | needs: tensor.broadcast | src: d2l-linalg | goal: predict output shape of reductions and normalise rows/columns correctly
- `linalg.matmul` Matrix products and shapes | needs: tensor.reduce | src: d2l-linalg, mit-1806 | goal: justify shapes of @, bmm, einsum and compute small products by hand

## M2 Autograd
- `calc.chain` Chain rule and Jacobian-vector products | needs: linalg.matmul | src: d2l-calculus, mit-1806 | goal: derive gradients of composite scalar functions by hand
- `autograd.graph` Computational graph and backward() | needs: calc.chain | src: d2l-autograd, micrograd | goal: predict .grad after backward on a small graph
- `autograd.accum` Gradient accumulation, zero_grad, detach, no_grad | needs: autograd.graph | src: d2l-autograd | goal: predict grads across repeated backward calls and detached branches
- `autograd.engine` Build a scalar autograd engine | needs: autograd.accum | src: micrograd | goal: implement backward for + * tanh with topological sort, verified against PyTorch

## M3 Training loop
- `train.linreg` Linear regression from scratch | needs: autograd.accum | src: d2l-linreg-scratch | goal: train with manual SGD and match the closed-form solution
- `train.module` nn.Module, parameters, state_dict | needs: train.linreg | src: d2l-builders, pt-basics-model | goal: write a custom module and inspect and save its parameters
- `train.loop` Optimizer, loss, DataLoader, train/eval loop | needs: train.module | src: pt-basics-optim, d2l-linreg-concise | goal: write a correct loop with eval mode and no_grad from memory
- `train.softmax` Softmax and cross-entropy, numerically stable | needs: train.loop | src: d2l-softmax-scratch | goal: implement stable log-softmax and match F.cross_entropy

## M4 First real models
- `model.mlp` MLP on a real dataset | needs: train.softmax | src: d2l-mlp | goal: reach a target test accuracy on Fashion-MNIST
- `model.debug` Debugging training (overfit one batch, grad checks, LR) | needs: model.mlp | src: d2l-mlp, makemore | goal: diagnose a broken training run from its curves and grads
- `model.bigram` Character-level language model | needs: model.debug | src: makemore | goal: train a bigram/MLP char LM and report dev loss against a published number

<!-- Later modules (add as concept lines when you get there):
     M5 CNNs · M6 sequence models & attention · M7 transformer from scratch (CS336 A1)
     M8 training at scale · M9 research methods: reproduce a paper, ablations, writing
     M10 length generalization project -->

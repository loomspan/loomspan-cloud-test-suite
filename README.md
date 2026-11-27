# Loomspan Cloud test suite

Work on this suite starts immediately after Loomspan Cloud V1 is complete. The first execution-engine integration scenario comes from Cloud's PR 1 single-engine milestone. Its K3s manifests, probe definitions, and runner are preserved in [deploy/k3s](deploy/k3s/). They have been moved here for future integration and have not been adapted or run from this checkout.

## Execution-engine recovery scenario

Publish a pack with a deterministic skill to a disposable engine. Verify that a failed replacement publication leaves the working skill available. Then publish an update, replace the engine pod, and verify that Cloud restores the acknowledged publication on the new JVM. Invoke the skill through Cloud and check its exact result end to end. Framework determines the generation when it accepts the invocation.

When suite work begins, use the finished V1 interfaces and build artifacts to exercise that scenario. The [original runner and checkpoints](deploy/k3s/milestone/README.md) assume the old Cloud repository layout, including the Java build output, Go milestone probe, and database migrations. Interpret paths and commands in the archived deployment guides relative to that original checkout. The production roadmap and V1 contracts define the behavior to test. Treat the milestone's Go internals and probe assertions as historical implementation details.

The original implementation and test fixtures can be recovered from [the Cloud milestone commit](https://github.com/loomspan/loomspan-cloud/commit/75358f8).

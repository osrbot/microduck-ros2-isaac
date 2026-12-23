# Start here: pick your first route

First visit? Follow the pages in order. We check your computer before the first
command, start with the lighter ROS 2 route, and move into Isaac Sim after that.

<div class="md-tutorial-meta" role="list" aria-label="Page overview">
  <div role="listitem"><span>Reading time</span><strong>3 minutes</strong></div>
  <div role="listitem"><span>For</span><strong>First-time visitors</strong></div>
  <div role="listitem"><span>Terminals</span><strong>None yet</strong></div>
  <div role="listitem"><span>Next</span><strong>Check your computer</strong></div>
</div>

Want to try a move first? On a CPU, follow [Pick up a block with the beak](./production). You can skip the ROS 2 and Isaac Sim installation for this exercise.

## Check your computer first

- **View the model and move its joints:** prepare Ubuntu 24.04 and ROS 2 Jazzy.
- **Run physics simulation:** prepare Ubuntu 24.04, an NVIDIA GPU, and Isaac Sim.
- **Play policies and train motions:** install Isaac Lab as well.

The fully tested Isaac setup is **Isaac Sim 6.0.1 standalone + Isaac Lab 3.0.0
beta 2**. Check the [installation guide](./installation) before using a different version.

## Which route should you take?

<div class="md-route-grid md-route-grid-two">
  <div class="md-route-card md-route-orange">
    <span>ROUTE 1 · RECOMMENDED</span>
    <strong>Start with ROS 2</strong>
    <p>See the whole duck in RViz, move all 15 joints, then try the ready-made motion examples. No Isaac Sim needed.</p>
  </div>
  <div class="md-route-card md-route-aqua">
    <span>ROUTE 2 · AFTER ROS 2</span>
    <strong>Move on to Isaac Sim</strong>
    <p>Open the included USD, play one walking policy, then try the keyboard playground and training.</p>
  </div>
</div>

## The simple order

1. **Check the computer and install only what your route needs.**
2. **Try ROS 2 first.** It is faster to set up and easier to troubleshoot.
3. **Open Isaac Sim next.** Start with the included USD, then add policies.
4. **Train last.** Run the short five-iteration check before a long job.

::: tip No real robot is needed
All exercises run in simulation. Deploying to a physical robot requires driver integration and hardware testing.
:::

<div class="md-page-complete">
  <strong>Next: prepare your environment</strong>
  <p>Continue to the next page to check your computer, open a terminal, run commands, and check their results.</p>
</div>

"""Run the whole flow once against the REAL OpenAI API (costs money: 10 image calls).

Usage:
    conda activate hai
    python run_real.py assets/reference/section1_example.png "description of the sketch"

Saves image_a.png and step_1.png ... step_9.png into outputs/<timestamp>/.
"""
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from services.errors import PipelineError
from services.send_request import generate_instruction_images, generate_target_image
from services.prompts import INSTRUCTION_STEPS


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    load_dotenv()
    sketch = Path(sys.argv[1]).read_bytes()
    out = Path("outputs") / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    try:
        image_a = generate_target_image(sketch, sys.argv[2])
        (out / "image_a.png").write_bytes(image_a)
        print("image A saved")
        for step, image in zip(INSTRUCTION_STEPS, generate_instruction_images(image_a)):
            (out / f"step_{step.number}.png").write_bytes(image)
    except PipelineError as exc:
        print(f"FAILED at {exc.stage}: {exc.message}")
        return 1
    print(f"done, images in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

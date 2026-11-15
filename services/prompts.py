"""Prompts extracted from "Drawing assitant.docx".

Section I  (Generate target image): user sketch + user description, no extra prompt.
Section II (Generate instruction images): 9 step prompts, each sent with image A.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class StepPrompt:
    number: int
    title: str
    prompt: str


def build_target_prompt(description: str) -> str:
    """Section I: the prompt is the user's description of their sketch."""
    return description.strip()


INSTRUCTION_STEPS: tuple[StepPrompt, ...] = (
    StepPrompt(
        number=1,
        title='Construct the Head and Establish Proportions',
        prompt=(
            'Using the attached finished portrait as the reference, create an illustration of the initial construction stage for a beginner drawing tutorial.' "\n"
            'Preserve the reference image’s viewing angle, head size, face position, and facial proportions. Draw only the head outline, jawline, and chin. Add a cranial construction circle, a vertical facial centerline, and horizontal guidelines marking the hairline, eyes, base of the nose, and mouth. Along the eye line, use short marks to indicate the widths of both eyes and the gap between them.' "\n"
            'Derive these landmarks from the reference image rather than forcing the face into standard proportions. Do not draw the eyes, eyebrows, nose, lips, ears, hair, neck, or shoulders yet.' "\n"
            'Use black lines for the main contours and dashed lines for construction guides on a white background. No shading, filled areas, or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=2,
        title='Draw the eyes',
        prompt=(
            'Using the attached finished portrait as the reference, reconstruct the stage where the eyes are drawn.' "\n"
            'Preserve the reference image’s head outline, jawline, chin, and composition. Retain the construction guides, including the vertical centerline and the eye, nose, and mouth guidelines.' "\n"
            'Add only the eyes, including the upper and lower eyelid contours, iris outlines, and pupil outlines. Match the reference image’s eye shapes, angles, sizes, and spacing. Keep the irises and pupils unfilled.' "\n"
            'Do not draw the eyebrows, nose, lips, ears, hair, neck, or shoulders yet.' "\n"
            'Use simple black lines on a white background, with dashed construction guides. No shading or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=3,
        title='Draw the Eyebrows',
        prompt=(
            'Using the attached finished portrait as the reference, reconstruct the stage where the eyes and eyebrows have been drawn.' "\n"
            'Match the reference image’s head outline, jawline, chin, eyes, and facial proportions. Add both eyebrows, matching their positions, curves, lengths, and distances above the eyes. Draw the eyebrows using simple outlines with white interiors. Do not fill them or draw individual hairs.' "\n"
            'Retain the vertical centerline and horizontal construction guidelines. Do not draw the nose, lips, ears, hair, neck, or shoulders yet.' "\n"
            'Use only black lines on a white background, with dashed construction guides. No shading or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=4,
        title='Draw the nose',
        prompt=(
            'Using the attached finished portrait as the reference, reconstruct the stage where the eyes, eyebrows, and nose have been drawn.' "\n"
            'Preserve the reference image’s face shape and all previously introduced features. Add the nose using minimal lines to describe its tip, wings, and nostrils. Match the character’s nose width, length, and position. Do not replace the nose with a closed triangular shape.' "\n"
            'Retain the construction guidelines. Add two dashed vertical guides extending downward from the inner eye corners to help check the nose width.' "\n"
            'Do not draw the lips, ears, hair, neck, or shoulders yet. Use black lines on a white background, with no shading or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=5,
        title='Draw the mouth',
        prompt=(
            'Using the attached finished portrait as the reference, reconstruct the stage where the eyes, eyebrows, nose, and mouth have been drawn.' "\n"
            'Preserve the reference image’s proportions and the positions and shapes of all existing features. Add the line where the lips meet, the upper lip outline, and the lower lip outline. Match the character’s mouth width, lip curvature, mouth corners, and expression. Leave the interiors of the lips white.' "\n"
            'Retain the vertical centerline, eye line, and nose and mouth guidelines as dashed lines. Do not draw the ears, hair, neck, or shoulders yet.' "\n"
            'Use only simple black lines on a white background. No shading or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=6,
        title='Draw the ears',
        prompt=(
            'Using the attached finished portrait as the reference, reconstruct the stage where the facial features are complete and the ears are added.' "\n"
            'Preserve the reference image’s head outline, eyes, eyebrows, nose, and mouth. Draw both ears according to their visible positions, sizes, and shapes, using an outer contour and a few simple internal lines. Do not invent details for parts of the ears hidden by hair in the reference image.' "\n"
            'Retain the construction guidelines. Add dashed horizontal alignment guides indicating the tops and bottoms of the ears.' "\n"
            'Do not draw the hair, neck, or shoulders yet. Use black lines on a white background, with no shading or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=7,
        title='Draw the hair',
        prompt=(
            'Using the attached finished portrait as the reference, reconstruct the stage where the face, ears, and hair have been drawn.' "\n"
            'Preserve the character’s identity, facial proportions, and feature positions. Add the outer hair silhouette, hairline, parting, and main curves defining the hair masses. Match the reference image’s hair direction, volume, and length. Remove any head or ear outlines that the hair covers.' "\n"
            'Use only a few curved lines to describe the hair. Do not draw individual strands or fill the hair. Retain the facial construction guidelines. Do not draw the neck or shoulders yet.' "\n"
            'Use black lines on a white background, with no shading or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=8,
        title='Draw the Neck and Shoulders',
        prompt=(
            'Using the attached finished portrait as the reference, reconstruct the nearly finished stage before removing the construction guidelines.' "\n"
            'Include the face, eyes, eyebrows, nose, mouth, visible portions of the ears, and hair, preserving the reference image’s shapes and proportions. Add the two neck contours and shoulder lines, matching their widths, slopes, and positions in the reference. Correctly show where the hair overlaps the neck and shoulders.' "\n"
            'Retain the vertical centerline and horizontal facial construction guidelines as dashed lines so the learner can see the underlying structure.' "\n"
            'Use simple black lines on a white background. Do not add clothing or accessories. No shading or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=9,
        title='Remove Construction Lines and Finish',
        prompt=(
            'Using the attached finished portrait as the reference, create the final clean outline portrait.' "\n"
            'Preserve the character’s identity, expression, face shape, feature positions, hairstyle, neck, shoulders, proportions, and composition. Remove all construction circles, centerlines, horizontal guidelines, alignment guides, and measurement marks. Remove any lines hidden behind the hair or other features.' "\n"
            'Keep only the essential contours and details that a beginner can follow. Use thin, clear black lines with relatively consistent line weight on a white background. No shading, solid black areas, additional details, text, or decorative borders. Output one image only.'
        ),
    ),
)

NUM_INSTRUCTION_STEPS = len(INSTRUCTION_STEPS)  # 9


def build_instruction_prompt() -> str:
    """Section II in ONE request: image A + all 9 step prompts.

    The model must call the image_generation tool exactly 9 times, in step order,
    one image per step. Each call's prompt starts with "Step N:" so the backend
    can double-check the order.
    """
    header = (
        "The attached image is a finished portrait. Create a beginner drawing tutorial from it: "
        f"generate exactly {NUM_INSTRUCTION_STEPS} separate images, one per step below, in this exact order "
        f"(Step 1 first, Step {NUM_INSTRUCTION_STEPS} last). Make one image_generation call per step and "
        "start each call's prompt with \"Step N:\" (N = step number). Every image must use the attached "
        "portrait as the reference and follow its step's instructions exactly. Do not merge steps, skip "
        "steps, or put several steps in one image.\n\n"
        "Consistency across all 9 images (very important): the 9 images are successive stages of ONE "
        "drawing of the SAME person, so a learner can redraw it step by step. In every image keep exactly "
        "the same canvas size, head size, head position, and face shape (head outline, jawline, chin). "
        "Once a feature has been drawn, copy it unchanged into every later step: the same eyes, eyebrows, "
        "nose, and mouth, with the same shapes, sizes, and positions. Draw the ears once (Step 6) and keep "
        "them identical afterwards, attached to the sides of the head where they are in the reference. "
        "Draw the hairstyle once (Step 7) and keep the identical hairstyle in Steps 8 and 9, matching the "
        "reference portrait's hairstyle, hairline, parting, length, and volume. Each step "
        "only adds what its instructions ask for; it never redraws, restyles, or moves earlier parts. "
        "Write the same consistency requirement into each image_generation call's prompt."
    )
    steps = "\n\n".join(f"Step {s.number}: {s.title}\n{s.prompt}" for s in INSTRUCTION_STEPS)
    return f"{header}\n\n{steps}"

"""Prompts extracted from "Drawing assitant.docx", rewritten to follow how portrait artists
work (Loomis / academic method): big shapes before small ones, structure before detail,
proportions measured against the reference, helper lines erased once they are used.
The gold images in assets/reference/ show the expected line-art style.

Section I  (Generate target image): user sketch + the user's description (optional), read as a
           beginner's intent and turned into a line-art portrait (build_target_prompt). "Generate again"
           also sends the previous proposal, which the model changes only where asked.
           Upload: a photo of a real person is turned into the same kind of proposal (build_photo_prompt);
           a proposal made from a photo is changed by text only (build_photo_refine_prompt).
Section II (Generate instruction images): one request per step. Step 1 is sent with image A;
           step N with image A + the image of step N-1, which it edits, so the steps line up.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class StepPrompt:
    number: int
    title: str
    prompt: str


FIRST_PROPOSAL_PROMPT = (
    "The attached image is a rough sketch of a face, drawn by a beginner who is learning to draw "
    "portraits. Turn it into the finished portrait they imagined; they will then learn to draw it step "
    "by step, so it must be a portrait a person can draw with a pencil."
)

REFINE_PROMPT = (
    "Two images are attached. The first is a beginner's rough sketch of a face, which they have updated "
    "by drawing new or corrected parts. The second is the previous proposal portrait, made from an earlier "
    "version of that sketch; the beginner did not fully agree with it. Create the new proposal by changing "
    "the previous one: keep it as the base, with the same person, line style, and composition, and "
    "everything the beginner did not ask to change. Compare the updated sketch with the previous proposal "
    "to find what was added or redrawn, and change only those parts, plus whatever the description below "
    "asks for that the previous proposal does not show yet."
)

PHOTO_PROMPT = (
    "The attached image is a photo of a real person, uploaded by a beginner who is learning to draw "
    "portraits. Turn it into a portrait drawing of this person; they will then learn to draw it step by "
    "step, so it must be a portrait a person can draw with a pencil."
)

# How to turn a photo into line art: keep the likeness, leave out what a line drawing cannot show.
PHOTO_AS_LIKENESS = (
    "Keep the likeness: the same head shape, tilt, and turn, the same proportions and placement of the "
    "eyes, nose, mouth, and ears, the same hairstyle and hairline, and the same expression. Leave out what "
    "a clean line drawing cannot show: colour, skin texture, makeup, lighting, and shadows; draw each "
    "feature with clear contours instead. Leave out the background, other people, and objects; show "
    "clothing only as a simple outline at the neck and shoulders."
)

# Generate again for a proposal made from a photo: only the previous proposal and the beginner's text.
PHOTO_REFINE_PROMPT = (
    "The attached image is the previous proposal portrait, a line drawing made from a photo of a real "
    "person, for a beginner who is learning to draw portraits. Below, the beginner describes how they want "
    "the person to look. Create the new proposal by changing the previous one: keep it as the base, with "
    "the same person and likeness, line style, and composition. Change only the parts that do not match the "
    "description yet, so that the new proposal matches all of it; keep everything else exactly as it is. "
    "Parts the description already matches stay unchanged, even if they are mentioned again."
)

# How to read a beginner's sketch: as intent, the way a portrait artist would, not as exact lines.
SKETCH_AS_INTENT = (
    "Read the sketch as intent, not as exact lines. Keep what it says about the person: the head shape "
    "and tilt, the overall proportions, where each feature sits, the hairstyle, and the expression. But "
    "draw every feature as a real one, the way a skilled portrait artist would: eyes with eyelids, irises, "
    "and pupils even where the sketch shows only an empty outline; a believable nose, mouth, and ears; "
    "hair with volume. Make it a believable person with natural proportions, not a cartoon, while keeping "
    "the distinctive traits of the sketch. Where the sketch and the description disagree, follow the "
    "description. Add nothing that neither asks for: no accessories, clothing details, or background."
)

# The proposal is what the 9 instruction steps are made from, so it uses the same line-art style.
PROPOSAL_STYLE = (
    "Style: a clean, finished line drawing in black on a pure white background, like a careful pencil "
    "outline portrait: clear contours of even weight, no shading, no filled areas, no colour, no text. "
    "Show the head, the neck, and the top of the shoulders, facing the same way as in {source}, centered "
    "on a portrait-format page, with the head in the upper part and the shoulders below it. Output one "
    "image only."
)

NO_DESCRIPTION = "The beginner gave no written description; take everything from the sketch."


def build_target_prompt(description: str, refine: bool = False) -> str:
    """Section I. A first proposal from the sketch, or with `refine` (Generate again, the previous
    proposal is attached after the sketch) a changed version of the previous proposal.
    The description is optional."""
    description = description.strip()
    words = f"The beginner's description of the person:\n{description}" if description else NO_DESCRIPTION
    intro = REFINE_PROMPT if refine else FIRST_PROPOSAL_PROMPT
    return "\n\n".join([intro, SKETCH_AS_INTENT, words, PROPOSAL_STYLE.format(source="the sketch")])


def build_photo_prompt() -> str:
    """Upload: a photo of a real person -> a proposal in the same line-art style."""
    return "\n\n".join([PHOTO_PROMPT, PHOTO_AS_LIKENESS, PROPOSAL_STYLE.format(source="the photo")])


def build_photo_refine_prompt(description: str) -> str:
    """Generate again for a proposal made from a photo: the previous proposal changed as the text asks."""
    words = f"The beginner's description of the person:\n{description.strip()}"
    return "\n\n".join([PHOTO_REFINE_PROMPT, words, PROPOSAL_STYLE.format(source="the previous proposal")])


INSTRUCTION_STEPS: tuple[StepPrompt, ...] = (
    StepPrompt(
        number=1,
        title='Construct the Head and Establish Proportions',
        prompt=(
            'Using the attached finished portrait as the reference, draw the first stage of a portrait as an artist starts it: the overall head shape and the proportion guides, before any feature.' "\n"
            'Read the reference first: the tilt and turn of the head, its height and width, and where it sits on the page. Keep that same size and position.' "\n"
            'Construct the head: a circle for the rounded cranium, then the sides of the face coming down from it to the jaw corners and the chin. Draw the finished head contour (cranium, temples, cheeks, jawline, chin) as one solid line; the circle stays as a dashed guide.' "\n"
            'Add dashed guides: a vertical centerline through the middle of the face, following the tilt of the head and the line of symmetry; and horizontal lines at right angles to it for the hairline, the brow line, the eye line, the base of the nose, and the line where the lips meet. Let each horizontal line run a little past the head outline on both sides.' "\n"
            'Place the lines the way an artist measures: start from the classic proportions (eyes at about half the height of the head; hairline to brows, brows to nose base, and nose base to chin about equal thirds; the lips about one third of the way from nose base to chin), then compare with the reference and follow this face wherever it differs.' "\n"
            'On the eye line, make four short tick marks for the inner and outer corners of both eyes. Check them against the rule that the face is about five eye-widths wide at eye level, with one eye-width between the eyes, and again follow the reference where it differs.' "\n"
            'Do not draw the eyes, eyebrows, nose, lips, ears, hair, neck, or shoulders yet. No shading, filled areas, or text. Output one image only.'
        ),
    ),
    StepPrompt(
        number=2,
        title='Draw the eyes',
        prompt=(
            'Add the eyes. Each eye goes between its pair of tick marks on the eye line; erase those four tick marks, the eyes replace them.' "\n"
            'Draw the eyes as an artist who knows they are balls set in sockets: the lids wrap around the eyeball, so the upper lid is a curve whose highest point is usually nearer the inner side, and the lower lid is a flatter curve whose lowest point is nearer the outer side. Mark the small tear-duct notch at the inner corner. Draw the upper lid line a little heavier, with the eyelid fold as a lighter line above it. Draw the iris as a circle partly hidden by the upper lid, with a small pupil in its center, both unfilled. The dashed eye line stops at the eye corners.' "\n"
            'Take the shape, size, tilt, and gaze of the eyes from the portrait, and check that both eyes have the same size and sit at the same height on the eye line.' "\n"
            'Add nothing else: no eyebrows, nose, lips, ears, hair, neck, or shoulders yet.'
        ),
    ),
    StepPrompt(
        number=3,
        title='Draw the Eyebrows',
        prompt=(
            'Add the eyebrows, on the brow ridge along the brow line, above the eyes already drawn.' "\n"
            'Place each eyebrow the way artists check it: the inner end sits above the inner corner of the eye; the highest point of the arch is around two thirds of the way out, above the outer edge of the iris; the tail ends near a diagonal from the side of the nose through the outer corner of the eye. Then match the portrait: thickness, how straight or arched they are, and the distance to the eyes.' "\n"
            'Draw each eyebrow as one simple closed shape, fuller at the inner end and tapering toward the tail, with a white interior and no individual hairs.' "\n"
            'Add nothing else: no nose, lips, ears, hair, neck, or shoulders yet.'
        ),
    ),
    StepPrompt(
        number=4,
        title='Draw the nose',
        prompt=(
            'Add the nose.' "\n"
            'First add two dashed vertical guides from the inner corners of the eyes already drawn down to the nose-base line: in most faces the outer edges of the nostril wings line up with them. Then build the nose as artists do: a ball for the tip and two smaller balls for the nostril wings, resting on the nose-base line, shown as light dashed circles in this step only.' "\n"
            'Over that construction, draw only the lines that are really visible from the front: the underside of the tip, the curves of the two wings, the two nostril openings as small curved shapes, and at most two short soft lines for the sides of the bridge. Do not outline the whole nose, do not draw a full bridge line, and do not make a closed triangle. Take the nose width, length, and shape from the portrait.' "\n"
            'Add nothing else: no lips, ears, hair, neck, or shoulders yet.'
        ),
    ),
    StepPrompt(
        number=5,
        title='Draw the mouth',
        prompt=(
            'Erase only the three dashed circles that were used to build the nose (keep the two vertical nose-width guides), then add the mouth.' "\n"
            'Draw the mouth in the order artists do. First the line where the lips meet, on the lips guideline: it is the most important and darkest line of the mouth and is not straight; it dips slightly in the middle and turns at the corners. In many faces the mouth corners line up roughly below the pupils or the inner edges of the irises; check this against the eyes already drawn and follow the portrait.' "\n"
            'Then the upper lip: its outline with the dip in the middle (Cupid’s bow) under the small groove from the nose. Then the lower lip, usually fuller, shown by its lower edge, which can fade out toward the corners. Take the lip shapes, width, and expression from the portrait. Leave the lips white. The dashed lips guideline stops at the mouth corners.' "\n"
            'Add nothing else: no ears, hair, neck, or shoulders yet.'
        ),
    ),
    StepPrompt(
        number=6,
        title='Draw the ears',
        prompt=(
            'Add the ears on both sides of the head outline.' "\n"
            'As artists place them, the ears usually fit between the brow line and the nose-base line. Add short dashed horizontal ticks at the top and bottom of each ear, pointing outward from the head, to show this alignment. Follow the portrait where the ears sit higher, lower, or stick out more.' "\n"
            'Seen from the front the ears are foreshortened and look narrow. Draw the outer rim (helix), the inner curve (antihelix), and a hint of the earlobe and the small flap in front of the ear opening, with a few simple lines, attached to the existing head outline. Where the portrait hides part of an ear behind hair, do not invent it.' "\n"
            'Add nothing else: no hair, neck, or shoulders yet.'
        ),
    ),
    StepPrompt(
        number=7,
        title='Draw the hair',
        prompt=(
            'Add the hair around the head that is already drawn.' "\n"
            'Draw hair the way artists do: as big masses with volume, not as strands. Hair has thickness, so its outer silhouette sits above and outside the existing skull outline. Draw the hairline where the hair meets the forehead and temples, following the curve of the skull, and the parting if there is one. Inside the silhouette, add only a few long curved lines that show how the main locks flow from the parting or the crown. Take the hairstyle from the portrait: length, volume, direction, parting, and how much of the forehead and ears it covers.' "\n"
            'Then erase only what the hair now covers: the parts of the head outline, the ears, and the cranial circle under the hair. Everything else, including the face and the visible dashed guides, stays exactly as it is.' "\n"
            'Add nothing else: no neck or shoulders yet. No shading or filled areas.'
        ),
    ),
    StepPrompt(
        number=8,
        title='Draw the Neck and Shoulders',
        prompt=(
            'Add the neck and shoulders below the head that is already drawn.' "\n"
            'Think of the neck as a cylinder set under the skull: seen from the front its sides start under the ears, behind the corners of the jaw, and go down almost straight. The existing jawline and chin overlap the neck, so the neck lines start where they meet the jaw; do not redraw the jaw. From the base of the neck, the trapezius muscles slope down and outward into the shoulder lines. Add a small mark for the pit of the neck between the collarbones, and light lines for the collarbones only if they show in the portrait. Take the neck width, shoulder slope, and shoulder width from the portrait, and show where hair falls over the neck or shoulders.' "\n"
            'Leave the ends of the shoulder lines open toward the edges of the image. Keep all dashed guides. No clothing details beyond what the portrait shows as an outline.'
        ),
    ),
    StepPrompt(
        number=9,
        title='Remove Construction Lines and Finish',
        prompt=(
            'Finish the drawing, as an artist does after the construction is done.' "\n"
            'Erase every dashed line: the centerline, the horizontal guides, the nose-width guides, the ear ticks, and what is left of the cranial circle. Erase any line hidden behind hair or other features. Do not move, reshape, or add any solid line.' "\n"
            'Then refine the line weight of the existing lines the way artists do: slightly heavier where forms turn away or overlap and where shadows gather (the upper eyelids, the line where the lips meet, the nostrils, the jaw and chin against the neck); lighter on soft, lit edges such as the cheeks and the lower lip.' "\n"
            'No shading, solid black areas, extra details, text, or borders.'
        ),
    ),
)

NUM_INSTRUCTION_STEPS = len(INSTRUCTION_STEPS)  # 9


def build_step_prompt(step: StepPrompt) -> str:
    """Section II, one request per step: how to use the attached images, the method and style, the step.

    Step 1 gets only the finished portrait. Step N gets the drawing after step N-1 FIRST (the image
    to edit) and the finished portrait second (only to see what the new part looks like).
    """
    n = NUM_INSTRUCTION_STEPS
    if step.number == 1:
        images = (
            "The attached image is a finished portrait. It is the reference for a beginner drawing tutorial "
            f"in {n} steps, where each step adds to the drawing of the previous one; draw the first stage."
        )
    else:
        images = (
            f"This is step {step.number} of a beginner drawing tutorial in {n} steps; each step adds to the "
            "drawing of the previous step. Two images are attached.\n"
            f"Image 1 is the drawing after Step {step.number - 1}. This is the image you edit.\n"
            "Image 2 is the finished portrait the tutorial leads to. Use it only to see what the new part "
            "looks like.\n"
            "The result must be image 1 plus this step's additions, so that it overlays image 1 exactly: "
            "the same canvas size and framing, and every existing line (head outline, guides, features) in "
            "exactly the same place, size, and shape. Do not redraw, move, resize, restyle, or clean up "
            "anything already in image 1, and do not start again from image 2. Only add what this step asks "
            "for, and erase only what it says to erase. Place the new part by lining it up with the guides "
            "and features already in image 1; where image 1 differs slightly from image 2, image 1 wins."
        )
    method_and_style = (
        "Work like a portrait artist: big shapes before small ones, structure before detail. Each feature "
        "is placed by measuring and aligning it with the guides and with the other features, using the "
        "classic proportions only as a starting check; this person's real proportions always win.\n"
        "Style: clean line art on a pure white background, in a portrait-format canvas. Drawn parts are "
        "solid black lines; construction guides are thin, evenly dashed lines, lighter than the drawing. "
        "No shading, colour, or text. Output one image only."
    )
    return f"Step {step.number} of {n}: {step.title}\n\n{images}\n\n{method_and_style}\n\n{step.prompt}"

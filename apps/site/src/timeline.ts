/**
 * The VQGAN+CLIP era, from the two papers it grew from to the diffusion models that ended it.
 * Every date was checked against the source linked with it; where a source only gives the
 * month, so does the entry.
 */

export interface Moment {
  /** As a reader sees it: "17 December 2020", "April 2021". */
  when: string;
  /** The same date for `<time datetime>`, only as precise as `when`. */
  dateTime: string;
  title: string;
  text: string;
  source: { label: string; href: string };
  /** A gallery room that shows what this moment was about. */
  room?: string;
}

export const TIMELINE: readonly Moment[] = [
  {
    when: '17 December 2020',
    dateTime: '2020-12-17',
    title: 'VQGAN',
    text: 'Patrick Esser, Robin Rombach and Björn Ommer publish “Taming Transformers”, which teaches a model to rebuild images from a codebook of small pieces. It becomes the painter.',
    source: { label: 'arXiv', href: 'https://arxiv.org/abs/2012.09841' },
  },
  {
    when: '5 January 2021',
    dateTime: '2021-01-05',
    title: 'CLIP and DALL·E',
    text: 'OpenAI announces both on the same day. DALL·E is only shown, but CLIP, a model that knows which pictures go with which words, is published. It becomes the critic.',
    source: { label: 'OpenAI', href: 'https://openai.com/index/clip/' },
  },
  {
    when: 'January 2021',
    dateTime: '2021-01',
    title: 'The Big Sleep',
    text: 'Within weeks, Ryan Murdock (@advadnoun) shares a Colab notebook that lets CLIP steer BigGAN, and people start dreaming images from words.',
    source: {
      label: 'ML@Berkeley, “Alien Dreams”',
      href: 'https://mlberkeley.substack.com/p/clip-art',
    },
  },
  {
    when: 'April 2021',
    dateTime: '2021-04',
    title: 'VQGAN+CLIP',
    text: 'Katherine Crowson (@RiversHaveWings) puts VQGAN and CLIP together in a notebook anyone can run. Copies, forks and remixes spread through Colab, Discord and Twitter.',
    source: { label: 'Crowson et al., 2022', href: 'https://arxiv.org/abs/2204.08583' },
  },
  {
    when: 'Late May 2021',
    dateTime: '2021-05',
    title: '“unreal engine”',
    text: 'On EleutherAI’s Discord, someone notices that adding “unreal engine” to a prompt makes the dream look more real. The hunt for magic phrases begins.',
    source: {
      label: 'ML@Berkeley, “Alien Dreams”',
      href: 'https://mlberkeley.substack.com/p/clip-art',
    },
    room: 'trending-on-artstation',
  },
  {
    when: 'September 2021',
    dateTime: '2021-09',
    title: 'Text2Art',
    text: 'Fathy Rashad builds Text2Art.com: type a prompt, wait in a free queue, and your dream joins a public gallery. Hypnagogia is made in its memory.',
    source: { label: 'mfrashad/text2art', href: 'https://github.com/mfrashad/text2art' },
  },
  {
    when: '29 October 2021',
    dateTime: '2021-10-29',
    title: 'Disco Diffusion',
    text: 'Somnai releases Disco Diffusion, which swaps VQGAN for a diffusion model that CLIP still guides. The painter is about to change.',
    source: {
      label: 'alembics/disco-diffusion',
      href: 'https://github.com/alembics/disco-diffusion',
    },
  },
  {
    when: 'November 2021',
    dateTime: '2021-11',
    title: 'Dream by WOMBO',
    text: 'A phone app turns prompts into paintings. WOMBO never says which model it uses; experts suspect VQGAN+CLIP.',
    source: {
      label: 'The Next Web',
      href: 'https://thenextweb.com/news/wombo-dream-ai-app-turns-words-into-fan-art',
    },
  },
  {
    when: '26 January 2022',
    dateTime: '2022-01-26',
    title: 'The largest critics',
    text: 'OpenAI publishes CLIP RN50x64 and ViT-L/14, its biggest models yet. They judge more finely, and need far more memory to do it.',
    source: { label: 'openai/CLIP', href: 'https://github.com/openai/CLIP/commit/67fc250' },
  },
  {
    when: '6 April 2022',
    dateTime: '2022-04-06',
    title: 'DALL·E 2',
    text: 'OpenAI shows a diffusion model whose images look like photographs. Access is limited at first, but the bar for “an image from words” moves overnight.',
    source: {
      label: 'The Register',
      href: 'https://www.theregister.com/2022/04/07/openai_dalle2_ai/',
    },
  },
  {
    when: '18 April 2022',
    dateTime: '2022-04-18',
    title: 'The paper',
    text: 'A year after the notebook, Katherine Crowson and colleagues describe VQGAN+CLIP formally, just as the world moves on from it.',
    source: { label: 'arXiv', href: 'https://arxiv.org/abs/2204.08583' },
  },
  {
    when: 'June 2022',
    dateTime: '2022-06',
    title: 'DALL·E mini',
    text: 'Boris Dayma’s open model goes viral through meme threads, and is later renamed Craiyon.',
    source: {
      label: 'The Decoder',
      href: 'https://the-decoder.com/dall-e-mini-becomes-craiyon-and-hopefully-the-confusion-stops-now/',
    },
  },
  {
    when: '12 July 2022',
    dateTime: '2022-07-12',
    title: 'Midjourney',
    text: 'Midjourney opens its beta to everyone, through Discord.',
    source: {
      label: '@midjourney',
      href: 'https://twitter.com/midjourney/status/1547108864788553729',
    },
  },
  {
    when: '22 August 2022',
    dateTime: '2022-08-22',
    title: 'Stable Diffusion',
    text: 'Stability AI publishes Stable Diffusion’s weights for anyone to run. Diffusion wins, and the melting, repeating dreams of 2021 become history.',
    source: {
      label: 'Stability AI',
      href: 'https://stability.ai/news-updates/stable-diffusion-public-release',
    },
  },
];

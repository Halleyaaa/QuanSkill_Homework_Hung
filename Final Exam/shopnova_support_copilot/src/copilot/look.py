"""The look of the pages: a garden party in sage green, ivory and brass. Colours and fonts are in .streamlit/config.toml; this file adds
what Streamlit has no setting for. Every colour here must work on the light and on the dark page."""

# An import must be the first line of its own style tag. Only the name of the shop uses this handwriting.
SIGNATURE = "@import url('https://fonts.googleapis.com/css2?family=WindSong:wght@500&display=swap');"

LOOK = """
/* the name of the shop is signed by hand, the rest is engraved */
[data-testid='stMain'] h1{font-weight:500;letter-spacing:.09em;text-transform:uppercase;line-height:1.2;font-size:1.45rem;}
[data-testid='stMain'] h1 em{font-family:'WindSong',cursive;font-style:normal;font-weight:500;display:block;font-size:1.75em;line-height:1.3;letter-spacing:0;text-transform:none;}
[data-testid='stMain'] h2{font-weight:600;letter-spacing:.01em;font-variant-numeric:lining-nums;}
/* the sidebar is calm: one flat colour, dark text, thin lines, and only the open page stands out */
[data-testid='stSidebarNavLink']{border-radius:.6rem;padding-left:.75rem;color:inherit;}
[data-testid='stSidebarNavLink'] *{color:inherit !important;font-weight:500;}
[data-testid='stSidebarNavLink']:hover{background:rgba(138,150,111,.18);}
[data-testid='stSidebarNavLink'][aria-current='page']{background:#4F6342;color:#FBF8EF;}
[data-testid='stSidebar'] [data-testid='stCaptionContainer']{opacity:.8;}
[data-testid='stMain'] hr,[data-testid='stSidebar'] hr,[data-testid='stSidebarNavSeparator']{height:1px !important;min-height:1px;padding:0 !important;border:0 !important;background:rgba(138,150,111,.4) !important;}
[data-testid='stSidebarNavSeparator']{margin:.75rem 0 1rem;}
[data-testid='stSidebar'] hr{margin:.5rem 0;}
/* buttons: ribbon green for the main one, a thin line for the others */
[data-testid='stMain'] :is([data-testid^='stBaseButton-primary'],[data-testid^='stBaseButton-secondary']),[data-testid='stSidebar'] [data-testid='stBaseButton-secondary']{padding-left:1.15rem;padding-right:1.15rem;}
[data-testid^='stBaseButton-primary']{letter-spacing:.03em;box-shadow:0 2px 8px rgba(40,55,30,.22);transition:background .2s,box-shadow .2s;}
[data-testid^='stBaseButton-primary']:hover{background:#3E5034;border-color:#3E5034;box-shadow:0 3px 12px rgba(40,55,30,.32);}
[data-testid^='stBaseButton-secondary'],[data-testid='stPopoverButton']{border-color:#8A966F;background:transparent;transition:background .2s;}
/* "Forgot password?" is a line of text, not a button */
.st-key-to_forgot button{text-decoration:underline;text-underline-offset:.25em;padding:0 .25rem;}
[data-testid^='stBaseButton-secondary']:hover,[data-testid='stPopoverButton']:hover{background:rgba(138,150,111,.2);border-color:#8A966F;color:inherit;}
:is(button,a,summary):focus-visible{outline:2px solid #B08D57 !important;outline-offset:2px;}
/* forms are cards on the table; messages carry a ribbon on their left side */
[data-testid='stForm']{padding:1.5rem;box-shadow:0 6px 24px rgba(60,70,45,.09);border-top:3px solid #B08D57;}
[data-testid='stAlertContainer']{border-left:4px solid currentColor;}
[data-testid='stTable'] th{background:rgba(138,150,111,.18);}
[data-testid='stTable'] :is(th,th *){font-weight:600;color:inherit;}
/* chat: a question and its answer are one card with the same edges; the icon stands beside the label, and the text starts below it */
[class*='st-key-qa_']{border:1px solid #8A966F;border-radius:1rem;overflow:hidden;margin-bottom:1rem;box-shadow:0 4px 16px rgba(60,70,45,.08);}
[data-testid='stChatMessage']{position:relative;padding:1rem 1.25rem;border-radius:0;background:transparent;}
[data-testid='stChatMessage']:has([aria-label='Chat message from user']){background:rgba(138,150,111,.24);border-bottom:1px solid rgba(138,150,111,.5);}
[data-testid='stChatMessageAvatarCustom']{position:absolute;top:1rem;left:1.25rem;background:rgba(138,150,111,.14);border-color:#8A966F;}
[data-testid='stChatMessage']:has([aria-label='Chat message from assistant']) [data-testid='stChatMessageAvatarCustom']{background:#4F6342;border-color:#4F6342;}
[data-testid='stChatMessage']:has([aria-label='Chat message from assistant']) [data-testid='stChatMessageAvatarCustom'] *{color:#FBF8EF;}
[data-testid='stChatMessageContent']{margin:0;padding:0;}
[data-testid='stChatMessageContent']>[data-testid='stVerticalBlock']>[data-testid='stElementContainer']:first-child{display:flex;align-items:center;min-height:2rem;padding-left:2.75rem;}
@media (max-width:640px){[data-testid='stMain'] h1{font-size:1rem;letter-spacing:.03em;}[data-testid='stMain'] h2{font-size:1.65rem;}[data-testid='stForm']{padding:1rem;}[data-testid='stChatMessage']{padding:1rem .75rem;}[data-testid='stChatMessageAvatarCustom']{left:.75rem;}}
"""

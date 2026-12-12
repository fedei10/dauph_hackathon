import { arSA } from "@clerk/localizations";
/** Clerk's account screens: Arabic, with the sentences parents see first in Derja. */
export const derja: typeof arSA = {
  ...arSA,
  locale: "ar-TN",
  backButton: "ارجع",
  dividerText: "ولا",
  formButtonPrimary: "كمّل",
  formFieldLabel__emailAddress: "الإيمايل",
  formFieldLabel__emailAddress_username: "الإيمايل ولا الاسم",
  formFieldLabel__password: "كلمة السرّ",
  formFieldLabel__firstName: "الاسم",
  formFieldLabel__lastName: "اللقب",
  formFieldLabel__phoneNumber: "نومرو التليفون",
  formFieldInputPlaceholder__emailAddress: "اكتب الإيمايل متاعك",
  formFieldInputPlaceholder__password: "اكتب كلمة السرّ",
  formFieldInputPlaceholder__signUpPassword: "اختار كلمة سرّ",
  formFieldAction__forgotPassword: "نسيت كلمة السرّ؟",
  formFieldHintText__optional: "موش لازم",
  socialButtonsBlockButton: "كمّل بـ {{provider|titleize}}",
  signIn: {
    ...arSA.signIn,
    start: { ...arSA.signIn?.start, title: "ادخل لحسابك", subtitle: "مرحبا بيك من جديد", actionText: "ما عندكش حساب؟", actionLink: "اعمل حساب" },
  },
  signUp: {
    ...arSA.signUp,
    start: { ...arSA.signUp?.start, title: "اعمل حساب", subtitle: "باش ما يضيع شي كان تبدّل التليفون", actionText: "عندك حساب؟", actionLink: "ادخل" },
  },
};

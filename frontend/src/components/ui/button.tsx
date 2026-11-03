import type { ButtonHTMLAttributes } from 'react'
import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '../../lib/utils'

const buttonVariants = cva('btn', { variants: { variant: { default: 'btn-primary', secondary: 'btn-secondary', ghost: 'btn-ghost', destructive: 'btn-destructive' }, size: { default: '', sm: 'btn-sm', icon: 'btn-icon' } }, defaultVariants: { variant: 'default', size: 'default' } })
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonVariants> & { asChild?: boolean }
export function Button({ className, variant, size, asChild = false, ...props }: ButtonProps) { const Component = asChild ? Slot : 'button'; return <Component className={cn(buttonVariants({ variant, size, className }))} {...props} /> }

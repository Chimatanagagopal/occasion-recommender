import { Component } from 'react'

/** @extends {Component<{ children: import('react').ReactNode }, { hasError: boolean }>} */
export class ErrorBoundary extends Component {
  state = { hasError: false }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  componentDidCatch(error, info) {
    console.error('Product grid rendering failed:', error, info.componentStack)
  }

  render() {
    if (this.state.hasError) {
      return (
        <p
          className="rounded-xl border border-rose-200 bg-rose-50 p-5 text-rose-950"
          role="alert"
        >
          Some gift cards could not be displayed. Try another occasion.
        </p>
      )
    }

    return this.props.children
  }
}
